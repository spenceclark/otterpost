using static Problem;

public static class Policy
{
    public static bool NeedsRedelivery(Parcel p) =>
        p.ScanStatus == "attempt_failed" && p.DeliveredAt == null && !p.TrackingUncertain
        && p.BookingStatus is null or "suppressed";
    public static bool CanAssist(Parcel p) => NeedsRedelivery(p) && p.TaskId == null && p.EvidenceId == null;
    public static bool ConfirmationApplies(Parcel p, Guid evidence, long assignment) =>
        p.DeliveredAt == null && !p.TrackingUncertain && p.ScanStatus == "attempt_failed"
        && p.Assignment == assignment && p.EvidenceId == evidence;

    // Reuse this test both when offering slots and when committing a choice.
    // A declined or superseded proposal must never fall back to a different
    // booking automatically. Dispatch can still choose a slot explicitly.
    public static string[] DeliveryOptions(Parcel p, bool automated) =>
        NeedsRedelivery(p) && p.TaskId == null && p.EvidenceId != null && !string.IsNullOrWhiteSpace(p.Finding)
        && (!automated || !p.PremiumDeclined) ? ["standard-am"] : [];

    public static TaskDetail? DescribeTask(Parcel p) => p.TaskKind switch
    {
        "access" => new("Which entrance should the driver use?",
            p.ScanAt is DateTime at ? $"Delivery attempt failed at {Wire.Time(at)} London." : "Delivery attempt failed.",
            "Tracking shows no delivery. The depot has not verified an entrance.",
            p.TaskStatus == "claimed" ? "Call the depot and record the verified entrance." : "Claim the depot call."),
        "premium" => new("Approve the £5 premium slot, 09:00–12:00 London?",
            p.Finding ?? "The depot verified access.", "The failed attempt is still open. No booking has been submitted.",
            p.TaskStatus == "approved" ? "Submit the approved slot before expiry." : "Approve or reject before expiry."),
        _ => null
    };

    public static bool ApprovalValid(long version, long proposal, DateTime clock, DateTime expiry, string? slot, string? approvedSlot, Guid? reviewer) =>
        version == proposal && clock < expiry && slot == approvedSlot && reviewer != null;
    public static bool Sendable(Parcel p, bool automated, long assignment) =>
        p.SmsConsent && !p.SmsOptedOut && p.Fresh && !p.TrackingUncertain && p.DeliveredAt == null && p.Status == "queued" && p.DueAt <= p.ClockAt
        && (!automated || p.AutomationEnabled && p.Owner == "otto" && p.Assignment == assignment);
}
public sealed partial class Desk
{
    async Task<string> Assistance(Parcel p, Input x, Actor actor, Guid r)
    {
        var service = actor.Role == "otto";
        var ids = new { p.Workspace, p.Id, p.TaskId, actorId = actor.Id, x.Body, x.EvidenceId, x.Slot, x.ApprovalId, p.ControlVersion, p.ClockAt };
        switch (x.Action)
        {
            case "assist":
            case "premium":
                var premium = x.Action == "premium";
                if (premium)
                    Require(Policy.DeliveryOptions(p, service).Length > 0 && (!service || !string.IsNullOrWhiteSpace(x.InterruptId))
                        && p.EvidenceId == x.EvidenceId && x.Slot == "premium-am");
                else Require(Policy.CanAssist(p) && x.Slot == null);
                await Bump(p);
                await db.ExecuteAsync("""
                    INSERT INTO tasks(workspace_id,case_id,kind,status,slot,expires_at,version,interrupt_id)
                    VALUES(@Workspace,@Id,@kind,'open',@Slot,@ClockAt+interval '30 minutes',@ControlVersion,@InterruptId)
                    """, new { p.Workspace, p.Id, kind = premium ? "premium" : "access", x.Slot, p.ClockAt, p.ControlVersion, InterruptId = service ? x.InterruptId : null });
                await Record(p, actor.Name, premium ? "Approve premium morning slot for £5? Expires in 30 minutes." : "Call the depot to verify the entrance after the failed attempt.", true, r, service ? x.TraceId : null);
                break;
            case "claim":
                Require(p.TaskId != null && p.TaskId == x.EvidenceId && p.TaskKind == "access" && p.TaskStatus == "open");
                await db.ExecuteAsync("UPDATE tasks SET status='claimed',assignee=@actorId WHERE id=@TaskId", ids);
                await Bump(p); await Record(p, actor.Name, "Depot call claimed.", true, r); break;
            case "complete":
                Require(p.TaskKind == "access" && p.TaskId == x.EvidenceId && !string.IsNullOrWhiteSpace(x.Body) &&
                    x.Slot is null or "standard-am" or "premium-am" &&
                    await db.ExecuteAsync("""
                    UPDATE tasks SET status='completed',finding=@Body WHERE id=@TaskId AND assignee=@actorId AND status='claimed'
                    """, ids) == 1);
                await Bump(p);
                await Record(p, actor.Name, "Verified depot finding · " + x.Body, true, r);
                await Event(p, "operator.completed", actor, r, new { evidence_id = p.TaskId, x.Slot });
                break;
            case "late_finding":
                Require(!string.IsNullOrWhiteSpace(x.Body), "Enter the finding.", 422);
                // Like a private note, this cannot change control, invalidate a
                // current proposal, wake Otto or become verified evidence.
                Require(p.SupersededTaskId != null && p.SupersededTaskId == x.EvidenceId &&
                    await db.ExecuteAsync("""
                    UPDATE tasks SET finding=@Body WHERE workspace_id=@Workspace AND case_id=@Id
                      AND id=@EvidenceId AND kind='access' AND status='superseded'
                      AND assignee=@actorId AND finding IS NULL
                    """, ids) == 1, "This depot call is not awaiting a late finding.");
                await Record(p, actor.Name, "Late finding · superseded depot call · " + x.Body, true, r);
                break;
            case "reconcile":
                // 'submitting' is on the far side of the submission fence.
                // The worker can only GET this operation by its original ID.
                Require(p.BookingId != null && p.BookingId == x.EvidenceId &&
                    await db.ExecuteAsync("""
                    UPDATE bookings SET status='submitting' WHERE workspace_id=@Workspace AND case_id=@Id
                      AND id=@EvidenceId AND status='uncertain'
                    """, ids) == 1, "This booking is not awaiting reconciliation.");
                await Bump(p);
                await Record(p, actor.Name, $"Checking existing courier booking {p.BookingId}.", true, r);
                return "queued";
            case "approve":
            case "reject":
                Require(p.TaskKind == "premium" && p.TaskId == x.ApprovalId && p.TaskStatus == "open" && x.Slot == "premium-am");
                var approved = x.Action == "approve";
                Require(await db.ExecuteAsync("""
                    UPDATE tasks SET status=@status,decided_by=@actorId,version=version+1
                    WHERE id=@TaskId AND version=@ControlVersion AND expires_at>@ClockAt AND slot=@Slot
                    """, new { status = approved ? "approved" : "rejected", actorId = actor.Id, p.TaskId, p.ControlVersion, p.ClockAt, x.Slot }) == 1, "Proposal expired or superseded.");
                await Bump(p);
                await Record(p, actor.Name, approved ? "Premium slot approved." : "Premium slot rejected.", true, r);
                await Event(p, "approval.decided", actor, r, new { approved, approval_id = p.TaskId, interrupt_id = await db.ExecuteScalarAsync<string>("SELECT interrupt_id FROM tasks WHERE id=@TaskId", p) });
                break;
            case "book":
                Require(Policy.NeedsRedelivery(p) && p.EvidenceId != null && x.EvidenceId == p.EvidenceId);
                if (x.Slot == "premium-am")
                {
                    Require(p.TaskStatus == "approved" && p.TaskId == x.ApprovalId);
                    var a = await db.QuerySingleAsync("SELECT * FROM tasks WHERE id=@TaskId", ids);
                    Require(Policy.ApprovalValid(p.ControlVersion, a.version, p.ClockAt, a.expires_at, x.Slot, a.slot, a.decided_by), "Approval expired.");
                    await db.ExecuteAsync("UPDATE tasks SET status='used' WHERE id=@TaskId", ids);
                }
                else Require(x.ApprovalId == null && x.Slot != null && Policy.DeliveryOptions(p, service).Contains(x.Slot), "Invalid slot.");
                await Bump(p);
                await db.ExecuteAsync("""
                    INSERT INTO bookings(id,workspace_id,case_id,evidence_id,slot,approval_id,status,automated,assignment,due_at)
                    VALUES(@r,@Workspace,@Id,@EvidenceId,@Slot,@ApprovalId,'pending',@service,@Assignment,
                        (((@ClockAt AT TIME ZONE 'Europe/London')::date+1)+time '12:00') AT TIME ZONE 'Europe/London')
                    """, new { r, p.Workspace, p.Id, x.EvidenceId, x.Slot, x.ApprovalId, service, p.Assignment, p.ClockAt });
                await Record(p, actor.Name, $"Redelivery submitted ({x.Slot}). Awaiting courier confirmation.", true, r, service ? x.TraceId : null);
                return "queued";
        }
        return "accepted";
    }

    async Task Demo(Parcel p, Input x, Guid r)
    {
        if (x.Action == "replay")
        {
            await db.ExecuteAsync("UPDATE events SET acknowledged_at=NULL,retry_at=now(),attempts=0 WHERE workspace_id=@Workspace AND case_id=@Id AND NOT (event_type='followup.due' AND handled)", p);
            return;
        }
        if (x.Action is "depot_failed" or "depot_delivered" or "partner_delivered")
        {
            Require(p.DeliveredAt == null);
            var observed = p.ScanAt == p.ClockAt ? p.ClockAt.AddSeconds(1) : p.ClockAt;
            var scan = new Scan(x.RequestId, p.Reference, observed, x.Action == "depot_failed" ? "attempt_failed" : "delivered");
            if (x.Action == "partner_delivered")
            {
                await db.ExecuteAsync("""
                    INSERT INTO partner_feed AS f(workspace_id,shipment_id,revision,scan,available_at)
                    VALUES(@Workspace,@Shipment,1,@json::jsonb,next_poll(@ClockAt))
                    ON CONFLICT(workspace_id,shipment_id) DO UPDATE SET revision=f.revision+1,scan=excluded.scan,available_at=excluded.available_at
                    """, new { p.Workspace, p.Shipment, p.ClockAt, json = JsonSerializer.Serialize(scan, Wire.Json) });
                await Record(p, "Simulator", "Partner proof staged for the next poll.", true, r);
            }
            else
            {
                if (observed > p.ClockAt) await Move(p, observed);
                await Ingest(p, scan, "depot");
            }
            return;
        }
        var local = TimeZoneInfo.ConvertTimeFromUtc(p.ClockAt, Wire.London);
        var target = x.Action switch
        {
            "next_poll" => await db.ExecuteScalarAsync<DateTime>("SELECT next_poll(@ClockAt)", p),
            "morning_review" => TimeZoneInfo.ConvertTimeToUtc(local.Date.AddDays(local.Hour >= 8 ? 1 : 0).AddHours(8), Wire.London),
            "expire" => p.ClockAt.AddMinutes(31),
            "past_check" => p.DueAt?.AddMinutes(1),
            "before_restart" => p.DueAt?.AddMinutes(-10),
            "advance" => p.DueAt,
            "deliver" => p.DueAt?.AddMinutes(-1),
            _ => throw new Problem(403, "Invalid simulator command.")
        };
        Require(target > p.ClockAt);
        await Move(p, target!.Value);
        var suffix = x.Action is "next_poll" or "morning_review" ? " London" : "";
        await Record(p, "Simulator", $"Clock advanced to {Wire.Time(p.ClockAt)}{suffix}.", true, r);
        if (x.Action == "deliver") await Ingest(p, new Scan(x.RequestId, p.Reference, p.ClockAt, "delivered"), "depot");
    }
    async Task Move(Parcel p, DateTime at)
    {
        await db.ExecuteAsync("UPDATE workspaces SET clock_at=@at WHERE id=@Workspace", new { p.Workspace, at });
        p.ClockAt = at;
        await EscalateCalls();
        // Expiry is a control event. A pending submission must not outlive
        // its authority, even when the operator advances another parcel.
        var expired = await db.QueryAsync<string>("""
            WITH old AS (UPDATE tasks SET status='expired' WHERE workspace_id=@Workspace AND kind='premium'
              AND expires_at<=@at AND (status IN ('open','approved') OR
                 (status='used' AND EXISTS(SELECT FROM bookings WHERE approval_id=tasks.id AND status='pending')))
              RETURNING id,case_id),
            retired AS (UPDATE bookings SET status='suppressed' WHERE status='pending' AND approval_id IN (SELECT id FROM old))
            SELECT s.reference FROM old JOIN cases c ON c.workspace_id=@Workspace AND c.id=old.case_id
            JOIN shipments s ON s.workspace_id=c.workspace_id AND s.id=c.shipment_id
            """, new { p.Workspace, at });
        foreach (var reference in expired)
        {
            var item = await Get(SystemActor, reference, true);
            await Bump(item);
            await Record(item, "Dispatch", "Premium proposal expired. No booking authorised.", true);
        }
    }
}
