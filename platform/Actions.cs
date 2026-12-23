using static Problem;

public sealed partial class Desk
{
    static Actor SystemActor => new(Workspace, null, "Scheduler", "platform");
    async Task Lock()
    {
        // Workspace -> case is the common lock order for clock changes and effects.
        await db.ExecuteAsync("SELECT id FROM workspaces WHERE id=@Workspace FOR UPDATE", new { Workspace });
    }
    async Task<long> Record(Parcel p, string source, string body, bool staff = false, Guid? receipt = null) =>
        await db.ExecuteScalarAsync<long>("""
          WITH n AS (UPDATE cases SET last_sequence=last_sequence+1 WHERE workspace_id=@Workspace AND id=@Id RETURNING last_sequence)
          INSERT INTO timeline(workspace_id,case_id,sequence,occurred_at,source,body,audience,receipt_id)
          SELECT @Workspace,@Id,last_sequence,clock_at,@source,@body,@audience,@receipt FROM n,workspaces WHERE id=@Workspace
          RETURNING sequence
          """, new { p.Workspace, p.Id, source, body, audience = staff ? "dispatch" : "shared", receipt });

    async Task Event(Parcel p, string type, Actor actor, Guid cause, object? data = null, Guid? id = null)
    {
        await db.ExecuteAsync("""
          WITH added AS (
            INSERT INTO events(id,workspace_id,case_id,reference,case_version,assignment,sequence,event_type,
               actor_kind,actor_id,causation_id,occurred_at,payload)
            SELECT @eventId,c.workspace_id,c.id,@Reference,c.control_version,c.assignment,c.last_sequence,@type,
               @Role,@actorId,@cause,w.clock_at,@payload::jsonb
            FROM cases c JOIN workspaces w ON w.id=c.workspace_id WHERE c.id=@Id AND c.workspace_id=@Workspace
            RETURNING id)
          INSERT INTO deliveries(subscriber,event_id)
          SELECT s.id,added.id FROM subscriptions s JOIN cases c ON c.workspace_id=s.workspace_id AND c.id=@Id
            JOIN accounts a ON a.workspace_id=s.workspace_id AND a.id=s.principal CROSS JOIN added
            WHERE s.workspace_id=@Workspace AND NOT @type=ANY(s.excluded) AND NOT a.suspended
            AND (a.role='operator' OR (c.owner=a.id::text AND 'read'=ANY(a.permissions)))
          """, new { eventId = id ?? Guid.NewGuid(), p.Workspace, p.Id, p.Reference, type, actor.Role, actorId = actor.Id, cause, payload = JsonSerializer.Serialize(data ?? new { }, Wire.Json) });
    }
    async Task Bump(Parcel p)
    {
        p.ControlVersion = await db.ExecuteScalarAsync<long>("UPDATE cases SET control_version=control_version+1 WHERE workspace_id=@Workspace AND id=@Id RETURNING control_version", p);
    }
    async Task Cancel(Parcel p, string reason)
    {
        await db.ExecuteAsync("UPDATE cases SET sms_consent=false,consent_id=NULL WHERE id=@Id AND workspace_id=@Workspace", p);
        var changed = await db.ExecuteAsync("""
            UPDATE commitments SET status='cancelled' WHERE workspace_id=@Workspace AND case_id=@Id AND status IN ('scheduled','queued')
            """, p);
        await db.ExecuteAsync("""
            UPDATE sms_outbox o SET status='suppressed' FROM commitments f WHERE f.workspace_id=@Workspace AND f.case_id=@Id
            AND f.id=o.commitment_id AND f.workspace_id=o.workspace_id AND o.status='pending'
            """, p);
        if (changed > 0 || p.SmsConsent && p.Status != "sent") await Record(p, "Delivery service", reason);
    }
    internal async Task<Receipt> Execute(Actor actor, string reference, Input x)
    {
        Require(x.RequestId != Guid.Empty && x.Action != null && x.Body?.Length is not > 2000, "Invalid command.", 422);
        var service = actor.Role == "service";
        var action = x.Action!;
        var content = !service && action is ("subscribe" or "cancel" or "advance_and_deliver")
            ? x with { ExpectedVersion = null } : x;
        var hash = Wire.Hash(JsonSerializer.Serialize(content, Wire.Json));
        await db.OpenAsync();
        await using var tx = await db.BeginTransactionAsync();
        await Lock();
        var p = await Get(service ? SystemActor : actor, reference, true);
        var args = new { p.Workspace, p.Id, actorId = actor.Id, x.RequestId, action, hash };
        var receipt = await db.ExecuteScalarAsync<Guid?>("""
            INSERT INTO operations(workspace_id,case_id,actor_id,request_id,action,content_hash)
            VALUES(@Workspace,@Id,@actorId,@RequestId,@action,@hash) ON CONFLICT DO NOTHING RETURNING receipt_id
            """, args);
        if (receipt == null)
        {
            var previous = await db.QuerySingleOrDefaultAsync("""
                SELECT receipt_id,result::text AS result FROM operations WHERE workspace_id=@Workspace AND request_id=@RequestId
                AND case_id=@Id AND actor_id IS NOT DISTINCT FROM @actorId AND action=@action AND content_hash=@hash
                """, args) ?? throw new Problem(409, "Request ID already used for different input.");
            return previous.result == null ? new Receipt(x.RequestId, previous.receipt_id, p.ControlVersion, "accepted") :
                JsonSerializer.Deserialize<Receipt>((string)previous.result, Wire.Json)!;
        }
        if (service) Require(await db.ExecuteScalarAsync<bool>("""
            SELECT EXISTS(SELECT FROM accounts WHERE workspace_id=@Workspace AND id=@actorId
              AND NOT suspended AND @permission=ANY(permissions))
            """, new { p.Workspace, actorId = actor.Id, permission = action == "note" ? "notes" : action })
            && p.GrantActive && p.Owner == actor.Id.ToString() && p.DeliveredAt == null
            && p.ResolvedAt == null && x.Assignment == p.Assignment, "Assignment ended.", 403);
        if (action is not ("customer.message" or "note")) Require(x.ExpectedVersion == p.ControlVersion);
        var r = receipt.Value;
        var name = actor.Name;
        string Text() => !string.IsNullOrWhiteSpace(x.Body) ? x.Body : throw new Problem(422, "Enter a message.");
        var result = "accepted";
        Guid? submission = null;
        if (action is "customer.message" or "subscribe" or "reply" or "assist" or "takeover" or "assign" or "premium" or "book")
            Require(p.DeliveredAt == null || DispatchPolicy.AllowsAfterDelivery(p, action), "Investigation closed.");
        switch (action)
        {
            case "reopen_dispute":
            case "resolve_dispute":
                await Dispute(p, action == "reopen_dispute", actor, r, Text()); break;
            case "note":
                Require((!service && x.ExpectedVersion == null) || x.ExpectedVersion == p.ControlVersion);
                await AppendNote(p, actor, x, r, Text()); break;
            case "sms_reply":
            case "sms_select":
            case "sms_stop":
                result = await SmsCommand(p, x, actor, r);
                break;
            case "customer.message":
                await Record(p, name, Text(), false, r);
                await Event(p, "customer.message", actor, x.RequestId, new { body = Text(), channel = "web" }, r);
                break;
            case "subscribe":
                Require(p.CanRequestDelay, "No eligible check.");
                await Bump(p);
                await db.ExecuteAsync("UPDATE cases SET sms_consent=true,consent_id=@r,sms_enrollment=@EnrollmentId WHERE id=@Id AND workspace_id=@Workspace", new { p.Id, p.Workspace, r, Sms.EnrollmentId });
                const string body = "Text me only if my parcel is still late.";
                await Record(p, name, body, false, r);
                await Event(p, "customer.followup_requested", actor, x.RequestId, new { body }, r);
                break;
            case "cancel":
                Require(p.SmsConsent && p.Status != "sent");
                await Bump(p);
                await Cancel(p, "You cancelled the check. The delay text has been cancelled.");
                break;
            case "schedule":
                Require(p.SmsConsent && p.SmsEnrollment == Sms.EnrollmentId && p.CanPlan && Parcel.Minutes.Any(m => p.Eligible(m) && p.Eta.AddMinutes(m) == x.DueAt)
                    && (!service || x.EvidenceId == p.ConsentId), "Consent or deadline changed.");
                await Bump(p);
                var time = await db.ExecuteScalarAsync<DateTime>("""
                    INSERT INTO commitments(workspace_id,case_id,due_at,purpose,status,evidence_id,reason,operation_id)
                    VALUES(@Workspace,@Id,@DueAt,'delay_sms','scheduled',@ConsentId,'undelivered',@r)
                    ON CONFLICT(workspace_id,case_id,purpose) DO UPDATE SET generation=commitments.generation+1,
                      status='scheduled',due_at=excluded.due_at,fired_at=NULL,evidence_id=excluded.evidence_id,operation_id=excluded.operation_id
                    WHERE commitments.status='cancelled' RETURNING due_at
                    """, new { p.Workspace, p.Id, x.DueAt, p.ConsentId, r });
                await Record(p, name, $"I’ll check again at {Wire.Time(time)} and text you if it still hasn’t arrived. You can close this window.", false, r);
                break;
            case "send":
                Require(p.SmsEnrolled && !p.SmsOptedOut && p.SmsMode != "disabled" && p.SmsEnrollment == Sms.EnrollmentId &&
                    p.Status == "scheduled" && p.FiredAt != null && p.SmsConsent && p.Generation == x.Generation && p.DeliveredAt == null && !p.TrackingUncertain);
                await Bump(p);
                await QueueSms(p, service);
                await Record(p, name, "Delay text queued.", true, r); result = "queued"; break;
            case "release_sms":
                Require(actor.Role == "operator" && x.Generation == p.Generation && x.Body == null);
                submission = await ReserveSms(p, actor, r);
                result = "queued";
                break;
            case "reply": await Record(p, name, Text(), false, r); break;
            case "takeover":
            case "assign":
                var take = action == "takeover";
                var target = take ? "operator" : x.Principal.ToString()!;
                Require(take ? p.Owner != "operator" : p.Owner == "operator" && await db.ExecuteScalarAsync<bool>(
                    "SELECT EXISTS(SELECT FROM accounts WHERE workspace_id=@Workspace AND id=@Principal AND role='service' AND NOT suspended)",
                    new { p.Workspace, x.Principal }));
                await ChangeOwner(p, target, actor, r, take ? x.Body : Text().Trim());
                break;
            case "suspend":
            case "resume":
                var suspend = action == "suspend";
                Require(await db.ExecuteAsync("""
                    UPDATE accounts SET suspended=@suspend WHERE workspace_id=@Workspace AND id=@Principal
                      AND role='service' AND suspended<>@suspend
                    """, new { suspend, p.Workspace, x.Principal }) == 1);
                if (suspend)
                    foreach (var other in await db.QueryAsync<Parcel>(Query + " AND c.owner=@target AND c.resolved_at IS NULL FOR UPDATE OF c",
                        new { actor.Workspace, actor.Role, actor.Id, target = x.Principal.ToString() }))
                        await ChangeOwner(other, "operator", actor, r, "Service suspended.");
                await Record(p, name, $"Service {x.Principal} suspended={suspend}.", true, r);
                break;
            case "assist":
            case "claim":
            case "complete":
            case "late_finding":
            case "reconcile":
            case "book":
            case "premium":
            case "approve":
            case "reject":
                result = await Assistance(p, x, actor, r); break;
            default: await Demo(p, x, r); break;
        }
        var response = new Receipt(x.RequestId, r, await db.ExecuteScalarAsync<long>("SELECT control_version FROM cases WHERE workspace_id=@Workspace AND id=@Id", p), result);
        if (action == "schedule")
        {
            var scheduled = await Get(actor, reference);
            response = response with { CommitmentId = scheduled.CommitmentId, Generation = scheduled.Generation, DueAt = scheduled.DueAt, Assignment = scheduled.Assignment };
        }
        await db.ExecuteAsync("UPDATE operations SET result=@json::jsonb WHERE receipt_id=@r AND workspace_id=@Workspace",
            new { r, p.Workspace, json = JsonSerializer.Serialize(response, Wire.Json) });
        await tx.CommitAsync();
        // The receipt, arm and uncertain state are durable before any I/O. A
        // replay returns above without submitting the original message again.
        if (submission.HasValue) await SubmitReservedSms(submission.Value);
        return response;
    }

    async Task ChangeOwner(Parcel p, string owner, Actor actor, Guid r, string? note)
    {
        await Bump(p);
        await db.ExecuteAsync("""
          UPDATE cases SET owner=@owner,assignment=assignment+1 WHERE id=@Id AND workspace_id=@Workspace;
          UPDATE tasks SET status='superseded' WHERE workspace_id=@Workspace AND case_id=@Id AND status IN ('open','claimed','approved');
          UPDATE bookings SET status='suppressed' WHERE workspace_id=@Workspace AND case_id=@Id AND automated AND status='pending';
          WITH stale AS (UPDATE sms_outbox o SET status='suppressed' FROM commitments f
            WHERE f.workspace_id=@Workspace AND f.case_id=@Id AND f.workspace_id=o.workspace_id AND f.id=o.commitment_id
             AND o.status='pending' AND (o.automated OR o.channel='twilio') RETURNING o.commitment_id)
          UPDATE commitments SET status='scheduled' WHERE workspace_id=@Workspace AND id IN (SELECT commitment_id FROM stale)
          """, new { p.Workspace, p.Id, owner });
        await Record(p, actor.Name, (owner == "operator" ? "Dispatch took ownership. Pending automation superseded." : "Assigned to " + owner + ".") + " " + note, true, r);
        if (owner != "operator") await Event(p, "assignment.changed", actor, r, new { note });
    }
}
