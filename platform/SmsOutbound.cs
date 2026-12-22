using static Problem;

public static class SmsPolicy
{
    // Only this reviewed, single-segment GSM message is ever submitted. Never
    // interpolate the reference, model text or a browser-supplied message.
    public const string DelayText = "OtterPost: Your parcel is still on its way. Is there anything the driver should know?";

    public static bool CanRelease(Parcel p, ISmsGateway sms, bool automated, long assignment) =>
        sms.Mode == "live" && sms.ArmId is Guid arm && arm != Guid.Empty && sms.DailySegments > 0
        && sms.CustomerId != Guid.Empty && p.CustomerId == sms.CustomerId
        && p.SmsEnrollment == sms.EnrollmentId && p.SmsChannel == "twilio" && p.SmsStatus == "pending"
        && p.ScanStatus == "out_for_delivery" && p.FiredAt != null && p.ResolvedAt == null
        && !p.DisputeOpen && assignment == p.Assignment && Policy.Sendable(p, automated, assignment);

    // A late API response may arrive after a callback, including after delivery.
    // Preserve the strongest evidence independent of arrival order.
    public static string? Advance(string current, string status)
    {
        var next = status switch
        {
            "accepted" or "scheduled" or "queued" or "sending" => "queued",
            "sent" => "sent",
            "delivered" or "read" => "delivered",
            "undelivered" or "failed" or "canceled" => "failed",
            _ => throw new Problem(422, "Unknown SMS status.")
        };
        return current switch
        {
            "uncertain" => next,
            "queued" when next != "queued" => next,
            "sent" when next is "failed" or "delivered" => next,
            "failed" when next == "delivered" => next,
            _ => null
        };
    }
}

public sealed partial class Desk
{
    async Task QueueSms(Parcel p, bool service)
    {
        var live = Sms.Mode == "live";
        var message = live ? SmsPolicy.DelayText : $"OtterPost: {p.Reference} is still on its way. Is there anything the driver should know?";
        // A takeover can suppress an unsubmitted intent. Staff can requeue that
        // generation, but a submitted, failed or uncertain one is never reused.
        Require(await db.ExecuteAsync("""
            WITH f AS (UPDATE commitments SET status='queued' WHERE workspace_id=@Workspace AND case_id=@Id RETURNING *)
            INSERT INTO sms_outbox(workspace_id,commitment_id,generation,body,status,automated,assignment,channel)
            SELECT workspace_id,id,generation,@message,'pending',@service,@Assignment,@channel FROM f
            ON CONFLICT(workspace_id,commitment_id,generation) DO UPDATE
              SET status='pending',automated=@service,assignment=@Assignment,channel=@channel,body=@message
              WHERE sms_outbox.status='suppressed'
            """, new { p.Workspace, p.Id, p.Assignment, service, channel = live ? "twilio" : "simulated", message }) == 1);
    }

    sealed class Release
    {
        public Guid NotificationId { get; set; }
        public bool Automated { get; set; }
        public long Assignment { get; set; }
    }

    // The portal gets this check as a hint. The command repeats it under
    // the same workspace lock used by STOP, assignment changes and scans.
    async Task<Release?> Releasable(Parcel p)
    {
        if (Sms.Mode != "live" || Sms.ArmId == null) return null;
        var pending = await db.QuerySingleOrDefaultAsync<Release>("""
            WITH today AS (SELECT (clock_timestamp() AT TIME ZONE 'UTC')::date AS billing_day)
            SELECT o.notification_id, o.automated, o.assignment
            FROM sms_outbox o JOIN commitments f ON (f.workspace_id,f.id,f.generation) =
              (o.workspace_id,o.commitment_id,o.generation) CROSS JOIN today
            WHERE f.workspace_id=@Workspace AND f.case_id=@Id AND f.generation=@Generation
              AND o.status='pending' AND o.channel='twilio' AND o.body=@body
              AND NOT EXISTS (SELECT FROM sms_segment_spend WHERE arm_id=@ArmId)
              AND (SELECT coalesce(sum(segments),0) FROM sms_segment_spend
                   WHERE billing_day=today.billing_day) < @DailySegments
            """, new { p.Workspace, p.Id, p.Generation, body = SmsPolicy.DelayText, Sms.ArmId, Sms.DailySegments });
        return pending != null && SmsPolicy.CanRelease(p, Sms, pending.Automated, pending.Assignment) ? pending : null;
    }

    async Task<Guid> ReserveSms(Parcel p, Actor actor, Guid receipt)
    {
        var release = await Releasable(p) ?? throw new Problem(409, "SMS release unavailable. Check consent, tracking, authorisation and daily limit.");
        // Evaluate the cap and the charged date in the same SQL statement,
        // even when the eligibility check was just before UTC midnight.
        Require(await db.ExecuteAsync("""
            WITH today AS (SELECT (clock_timestamp() AT TIME ZONE 'UTC')::date AS billing_day)
            INSERT INTO sms_segment_spend(arm_id,notification_id,billing_day,segments)
            SELECT @ArmId,@NotificationId,today.billing_day,1 FROM today
            WHERE (SELECT coalesce(sum(segments),0) FROM sms_segment_spend
                   WHERE billing_day=today.billing_day) < @DailySegments
            ON CONFLICT DO NOTHING
            """, new { Sms.ArmId, release.NotificationId, Sms.DailySegments }) == 1);
        // Once this transaction commits a crash could mean provider acceptance.
        // Mark the one-shot commitment consumed, but report its independent
        // SMS outcome as uncertain until a response or signed callback arrives.
        Require(await db.ExecuteAsync("""
            UPDATE sms_outbox SET status='uncertain' WHERE notification_id=@NotificationId AND status='pending'
            """, release) == 1);
        await db.ExecuteAsync("UPDATE commitments SET status='sent' WHERE workspace_id=@Workspace AND case_id=@Id", p);
        await Bump(p);
        await Record(p, actor.Name, "Released one SMS. Awaiting provider status.", true, receipt);
        return release.NotificationId;
    }

    async Task SubmitReservedSms(Guid notificationId)
    {
        SmsSubmission result;
        try { result = await Sms.SubmitAsync(notificationId, SmsPolicy.DelayText); }
        catch (Exception e) when (e is HttpRequestException or OperationCanceledException or JsonException)
        {
            // No second POST. The committed uncertain state remains visible
            // even if the process dies before this method returns.
            return;
        }
        if (result.Status != "uncertain" || result.Sid != null)
            await ApplySmsStatus(notificationId, result.Sid, result.Status);
    }

    public Task SmsCallback(Guid notificationId, string sid, string status)
    {
        Require(!string.IsNullOrWhiteSpace(sid), "Missing SMS reference.", 422);
        Require(status != "uncertain", "Unknown SMS status.", 422);
        return ApplySmsStatus(notificationId, sid, status);
    }

    async Task ApplySmsStatus(Guid notificationId, string? sid, string status)
    {
        if (db.State != System.Data.ConnectionState.Open) await db.OpenAsync();
        await using var tx = await db.BeginTransactionAsync();
        await Lock();
        var operation = await db.QuerySingleOrDefaultAsync<Operation>("""
            SELECT o.provider_sid,o.status,o.body,c.workspace_id AS workspace,c.id,s.reference,f.trace_id,
                EXISTS(SELECT FROM sms_status_events WHERE notification_id=@notificationId
                       AND status IN ('sent','delivered','read')) AS published
            FROM sms_outbox o JOIN commitments f ON (f.workspace_id,f.id)=(o.workspace_id,o.commitment_id)
            JOIN cases c ON (c.workspace_id,c.id)=(f.workspace_id,f.case_id)
            JOIN shipments s ON (s.workspace_id,s.id)=(c.workspace_id,c.shipment_id)
            WHERE o.workspace_id=@Workspace AND o.notification_id=@notificationId AND o.channel='twilio'
              AND o.status NOT IN ('pending','suppressed') AND s.customer_id=@CustomerId AND c.sms_enrollment=@EnrollmentId
            FOR UPDATE OF o,c
            """, new { Workspace, notificationId, Sms.CustomerId, Sms.EnrollmentId })
            ?? throw new Problem(404, "Unknown SMS operation.");
        Require(sid != null || status == "failed", "Missing SMS reference.", 422);
        if (sid != null)
        {
            Require(operation.ProviderSid == null || operation.ProviderSid == sid, "SMS identity changed.");
            if (operation.ProviderSid == null)
                Require(await db.ExecuteAsync("""
                    UPDATE sms_outbox SET provider_sid=@sid WHERE notification_id=@notificationId
                      AND NOT EXISTS (SELECT FROM sms_outbox WHERE provider_sid=@sid)
                    """, new { sid, notificationId }) == 1, "SMS identity already linked.");
        }
        // Even an unfamiliar provider response can contain a usable SID.
        // Bind it without inventing a status or regressing an earlier callback.
        if (status == "uncertain") { await tx.CommitAsync(); return; }
        var next = SmsPolicy.Advance(operation.Status, status);
        await db.ExecuteAsync("""
            INSERT INTO sms_status_events(notification_id,status) VALUES(@notificationId,@status) ON CONFLICT DO NOTHING
            """, new { notificationId, status });
        if (next != null)
        {
            await db.ExecuteAsync("UPDATE sms_outbox SET status=@next WHERE notification_id=@notificationId", new { next, notificationId });
            var p = new Parcel { Workspace = operation.Workspace, Id = operation.Id, Reference = operation.Reference };
            if (next is "sent" or "delivered" && !operation.Published)
            {
                await Record(p, "Twilio SMS", operation.Body, trace: operation.TraceId);
                if (operation.TraceId != null)
                    await Event(p, "sms.receipt", SystemActor, notificationId,
                        new { trace_id = operation.TraceId, provider = "twilio" });
            }
            await Record(p, "SMS status", next switch
            {
                "sent" => "Delay text sent.",
                "delivered" => "Delay text delivered to your phone.",
                "failed" => "Delay text failed. Check your parcel updates here.",
                _ => "Delay text queued by the SMS provider."
            });
        }
        await tx.CommitAsync();
    }

    sealed class Operation
    {
        public Guid Workspace { get; set; }
        public Guid Id { get; set; }
        public string Reference { get; set; } = "";
        public Guid? TraceId { get; set; }
        public string? ProviderSid { get; set; }
        public bool Published { get; set; }
        public string Status { get; set; } = "";
        public string Body { get; set; } = "";
    }
}
