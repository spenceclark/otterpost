using static Problem;

public static class InboundPolicy
{
    // A STOP is an account preference, even when no investigation is open.
    // Ordinary chat never changes consent, including a later START message.
    public static string Route(string body, bool stopped, int cases)
    {
        if (body.Trim().ToUpperInvariant() is "STOP" or "STOPALL" or "UNSUBSCRIBE" or "CANCEL"
            or "END" or "QUIT" or "REVOKE" or "OPTOUT" or "OPT OUT") return "stopped";
        if (stopped || string.IsNullOrWhiteSpace(body) || cases == 0) return "ignored";
        return cases == 1 ? "routed" : "pending";
    }
}

public sealed partial class Desk
{
    // The gateway has already verified the signature, account, sender and
    // destination. No caller-supplied reference or actor can influence routing.
    public async Task ReceiveSms(string sid, string body)
    {
        Require(Sms.Mode != "simulated" && Sms.CustomerId != Guid.Empty, "SMS not enrolled.", 403);
        await db.OpenAsync();
        await using var tx = await db.BeginTransactionAsync();
        await Lock();
        var name = await db.ExecuteScalarAsync<string>("""
            SELECT display_name FROM accounts WHERE workspace_id=@Workspace AND id=@customer AND role='customer'
            """, new { Workspace, customer = Sms.CustomerId });
        if (name != null)
            await IntakeSms(new Actor(Workspace, Sms.CustomerId, name, "customer"), sid, body, null);
        await tx.CommitAsync();
    }

    // Execute already authenticated the actor, checked the expected version
    // and locked the workspace and chosen case. The simulator shares intake
    // with Twilio and cannot manufacture a live provider SID.
    async Task<string> SmsCommand(Parcel p, Input x, Actor actor, Guid receipt)
    {
        Require(actor.Role == "customer" && actor.Id == p.CustomerId
            && (Sms.Mode == "simulated" || actor.Id == Sms.CustomerId), "SMS not enrolled.", 403);
        if (x.Action == "sms_stop")
        {
            await StopSms(actor);
            return "stopped";
        }
        if (x.Action == "sms_select")
        {
            Require(p.DeliveredAt == null && p.ResolvedAt == null && !p.SmsOptedOut);
            // Explicit selection consumes only the oldest waiting message in
            // this enrollment. The request receipt handles browser retries.
            var pending = await db.QuerySingleOrDefaultAsync("""
                SELECT sid, id, body FROM sms_inbound
                WHERE workspace_id=@Workspace AND customer_id=@Id AND enrollment_id=@EnrollmentId
                  AND status='pending' ORDER BY received_at,id LIMIT 1 FOR UPDATE
                """, new { actor.Workspace, actor.Id, Sms.EnrollmentId })
                ?? throw new Problem(409, "No text is waiting for a parcel.");
            await db.ExecuteAsync("""
                UPDATE sms_inbound SET body=NULL, status='routed', case_id=@Id
                WHERE workspace_id=@Workspace AND sid=@sid
                """, new { p.Workspace, p.Id, sid = (string)pending.sid });
            await ShareSms(p, actor, (string)pending.body, (Guid)pending.id, receipt);
            return "accepted";
        }

        Require(Sms.Mode == "simulated" && x.Action == "sms_reply", "Use the enrolled phone.", 403);
        Require(!string.IsNullOrWhiteSpace(x.Body), "Enter a text.", 422);
        Require(p.DeliveredAt == null && p.ResolvedAt == null && !p.SmsOptedOut, "SMS unavailable.");
        return await IntakeSms(actor, "sim:" + receipt, x.Body!, receipt);
    }

    async Task<string> IntakeSms(Actor actor, string sid, string body, Guid? receipt)
    {
        // Claim the provider delivery before any effect. Store only a marker
        // unless the signed-in customer still needs to pick a case.
        var id = await db.ExecuteScalarAsync<Guid?>("""
            INSERT INTO sms_inbound(workspace_id,customer_id,sid,enrollment_id,simulated,status)
            VALUES(@Workspace,@Id,@sid,@EnrollmentId,@simulated,'ignored')
            ON CONFLICT DO NOTHING RETURNING id
            """, new { actor.Workspace, actor.Id, sid, Sms.EnrollmentId, simulated = receipt != null });
        if (id == null) return "duplicate";

        var open = await SmsCases(actor);
        var status = InboundPolicy.Route(body, open.Any(p => p.SmsOptedOut), open.Length);
        var target = status == "routed" ? open.Single() : null;
        await db.ExecuteAsync("""
            UPDATE sms_inbound SET status=@status, body=@pending, case_id=@target
            WHERE workspace_id=@Workspace AND sid=@sid
            """, new { actor.Workspace, sid, status, pending = status == "pending" ? body : null, target = target?.Id });

        if (status == "stopped") await StopSms(actor);
        if (status == "pending")
        {
            // Account-only SSE invalidation. No body, timeline entry, model
            // call or guessed investigation until the customer chooses.
            await db.ExecuteAsync("""
                WITH head AS (
                    INSERT INTO stream_heads(workspace_id,account_id,position) VALUES(@Workspace,@Id,1)
                    ON CONFLICT(workspace_id,account_id) DO UPDATE SET position=stream_heads.position+1
                    RETURNING workspace_id,account_id,position
                )
                INSERT INTO stream_events(workspace_id,account_id,position) SELECT * FROM head
                """, actor);
        }
        if (target != null) await ShareSms(target, actor, body, id.Value, receipt);
        return status == "routed" ? "accepted" : status;
    }

    async Task<Parcel[]> SmsCases(Actor actor) =>
        (await db.QueryAsync<Parcel>(Query +
            " AND c.resolved_at IS NULL AND s.delivered_at IS NULL ORDER BY c.id FOR UPDATE OF c", actor)).ToArray();

    async Task ShareSms(Parcel p, Actor actor, string body, Guid cause, Guid? receipt)
    {
        await Record(p, actor.Name + " · SMS", body, false, receipt);
        await Event(p, "customer.message", actor, cause, new { body, channel = "sms" }, receipt);
    }

    async Task StopSms(Actor actor)
    {
        // Never downgrade a real opt-out to a removable simulator fixture.
        var changed = await db.ExecuteAsync("""
            INSERT INTO sms_optouts(workspace_id,customer_id,simulated) VALUES(@Workspace,@Id,@simulated)
            ON CONFLICT(workspace_id,customer_id) DO UPDATE SET simulated=false
            WHERE sms_optouts.simulated AND NOT excluded.simulated
            """, new { actor.Workspace, actor.Id, simulated = Sms.Mode == "simulated" });
        if (changed == 0) return;
        await db.ExecuteAsync("""
            UPDATE sms_inbound SET status='ignored',body=NULL
            WHERE workspace_id=@Workspace AND customer_id=@Id AND status='pending'
            """, actor);
        foreach (var item in await SmsCases(actor))
        {
            const string notice = "SMS updates stopped. You can still follow this parcel here.";
            var cancelling = item.Status is "scheduled" or "queued" || item.SmsConsent && item.Status != "sent";
            if (cancelling) await Bump(item);
            await Cancel(item, notice);
            if (!cancelling) await Record(item, "Delivery service", notice);
        }
    }
}
