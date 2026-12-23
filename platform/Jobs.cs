using static Problem;

public class Jobs(IServiceScopeFactory scopes, ILogger<Jobs> logger) : BackgroundService
{
    static readonly long[] Beats = new long[4];
    public static bool Healthy => Beats.All(t => t > 0 && Stopwatch.GetElapsedTime(t) < TimeSpan.FromSeconds(15));
    protected override Task ExecuteAsync(CancellationToken cancel) => Task.WhenAll(
        Loop(0, d => d.Timers(), cancel), Loop(1, d => d.Poll(), cancel), Loop(2, d => d.Booking(), cancel), Loop(3, d => d.Publish(), cancel));
    async Task Loop(int index, Func<Desk, Task> run, CancellationToken cancel)
    {
        while (!cancel.IsCancellationRequested)
        {
            try
            {
                await using var scope = scopes.CreateAsyncScope();
                await run(scope.ServiceProvider.GetRequiredService<Desk>());
                Beats[index] = Stopwatch.GetTimestamp();
            }
            catch (Exception e)
            {
                logger.LogWarning("Worker {Index} retry {Kind} {State}", index, e.GetType().Name, (e as PostgresException)?.SqlState);
            }
            await Task.Delay(300, cancel);
        }
    }
}
public sealed partial class Desk
{


    public async Task Timers()
    {
        await db.OpenAsync();
        await using var tx = await db.BeginTransactionAsync();
        await Lock();
        await EscalateCalls();
        var p = await db.QueryFirstOrDefaultAsync<Parcel>(Query + " " + """
            AND c.resolved_at IS NULL AND f.due_at<=w.clock_at AND
            ((f.status='scheduled' AND f.fired_at IS NULL) OR
             (@simulated AND f.status='queued' AND o.channel='simulated' AND o.status='pending'
                 AND t.next_poll_at>w.clock_at AND t.failures=0))
            ORDER BY f.due_at,c.id LIMIT 1 FOR UPDATE OF c SKIP LOCKED
            """, new { SystemActor.Workspace, SystemActor.Role, SystemActor.Id, simulated = Sms.Mode == "simulated" });
        if (p == null) { await tx.CommitAsync(); return; }

        if (p.Status == "scheduled")
        {
            var id = await db.ExecuteScalarAsync<Guid>("UPDATE commitments SET fired_at=@ClockAt WHERE workspace_id=@Workspace AND case_id=@Id RETURNING id", p);
            var delay = (long)(p.ClockAt - p.DueAt!.Value).TotalSeconds;
            await Record(p, "Scheduler", delay > 0 ? $"Check due. Picked up {delay}s late." : "Check due on time.", true);
            await Event(p, "followup.due", SystemActor, id, new { commitment_id = id, p.Generation });
        }
        else
        {
            var row = await db.QuerySingleAsync("""
                SELECT o.* FROM sms_outbox o JOIN commitments f ON f.id=o.commitment_id AND f.generation=o.generation AND f.workspace_id=o.workspace_id
                WHERE f.workspace_id=@Workspace AND f.case_id=@Id AND o.status='pending' FOR UPDATE OF o
                """, p);
            if (Policy.Sendable(p, row.automated, row.assignment))
            {
                var id = await db.ExecuteScalarAsync<Guid>("""
                    UPDATE sms_outbox SET status='sent',simulated_receipt=gen_random_uuid()
                    WHERE workspace_id=@Workspace AND commitment_id=@commitment AND generation=@Generation RETURNING simulated_receipt
                    """, new { p.Workspace, commitment = (Guid)row.commitment_id, p.Generation });
                await db.ExecuteAsync("UPDATE commitments SET status='sent' WHERE workspace_id=@Workspace AND case_id=@Id", p);
                await Record(p, "Simulated SMS", row.body, false, p.PromiseOperation);
                await Event(p, "sms.receipt", SystemActor, id, new { operation_id = p.PromiseOperation });
            }
            else
            {
                await db.ExecuteAsync("""
                    UPDATE sms_outbox SET status='suppressed' WHERE workspace_id=@Workspace AND commitment_id=@commitment AND generation=@Generation;
                    UPDATE commitments SET status='scheduled' WHERE workspace_id=@Workspace AND case_id=@Id
                    """, new { p.Workspace, commitment = (Guid)row.commitment_id, p.Generation, p.Id });
                await Record(p, "Scheduler", "Stale automated text suppressed. Follow-up remains due.", true);
            }
        }
        await tx.CommitAsync();
    }

    string Partner => config["COURIER_URL"] ?? throw new InvalidOperationException("Courier URL required.");
    public async Task Poll()
    {
        var row = await db.QueryFirstOrDefaultAsync("""
            WITH due AS (
              SELECT t.workspace_id,t.shipment_id,s.reference,w.clock_at FROM tracking t
              JOIN workspaces w ON w.id=t.workspace_id JOIN shipments s ON s.workspace_id=t.workspace_id AND s.id=t.shipment_id
              JOIN cases c ON c.workspace_id=t.workspace_id AND c.shipment_id=t.shipment_id
              WHERE c.resolved_at IS NULL AND t.next_poll_at<=w.clock_at AND coalesce(t.lease_until,now())<=now()
                AND coalesce(t.retry_at,now())<=now()
              ORDER BY t.next_poll_at,t.shipment_id LIMIT 1 FOR UPDATE OF t SKIP LOCKED)
            UPDATE tracking t SET claim_token=gen_random_uuid(),lease_until=now()+interval '10 seconds' FROM due
            WHERE t.workspace_id=due.workspace_id AND t.shipment_id=due.shipment_id RETURNING t.*,due.reference,due.clock_at
            """);
        if (row == null) return;
        DateTime clock = row.clock_at;
        long cursor = row.last_cursor;
        string reference = row.reference;
        var url = $"{Partner}/tracking/{row.workspace_id}/{row.shipment_id}?after={cursor}&asOf={clock:O}";
        Observation? observation = null;
        var failed = false;
        try
        {
            using var response = await clients.CreateClient("internal").GetAsync(url);
            response.EnsureSuccessStatusCode();
            if (response.StatusCode != System.Net.HttpStatusCode.NoContent)
            {
                observation = await response.Content.ReadFromJsonAsync<Observation>(Wire.Json);
                failed = observation?.Scan == null || observation.Cursor < cursor || observation.Scan.Reference != reference;
            }
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException) { failed = true; }
        await db.OpenAsync();
        await using var tx = await db.BeginTransactionAsync();
        await Lock();
        var p = await Get(SystemActor, reference, true);
        if (!await db.ExecuteScalarAsync<bool>("SELECT true FROM tracking WHERE claim_token=@token AND lease_until>clock_timestamp() FOR UPDATE", new { token = (Guid)row.claim_token })) return;
        var outcome = "unchanged";
        if (!failed && p.DeliveredAt == null && observation?.Cursor > cursor)
        {
            try { outcome = await Ingest(p, observation.Scan, "partner"); cursor = observation.Cursor; }
            catch (Problem) { failed = true; }
        }
        int failures = failed ? row.failures + 1 : 0;
        if (failures == 3) await Record(p, "Last-mile partner", "Tracking unavailable after three attempts. Delay texts are on hold.", true);
        if (!failed && row.failures >= 3) await Record(p, "Last-mile partner", "Tracking restored.", true);
        await db.ExecuteAsync("""
            UPDATE tracking SET last_cursor=@cursor,last_poll_at=@clock,last_outcome=@outcome,poll_count=poll_count+1,
              failures=@failures,claim_token=NULL,lease_until=NULL,
              retry_at=CASE WHEN @retry THEN now()+(@failures+random()/2)*interval '1 second' END,
              next_poll_at=CASE WHEN @retry THEN next_poll_at ELSE next_poll(@clock) END
            WHERE workspace_id=@Workspace AND shipment_id=@Shipment
            """, new { cursor, clock, outcome = failed ? "unavailable" : outcome, failures, retry = failures is 1 or 2, p.Workspace, p.Shipment });
        await tx.CommitAsync();
    }

    public async Task Booking()
    {
        // Commit a submission fence before making the HTTP call. A worker crash
        // after this point may only reconcile the operation, never resubmit it.
        var work = await db.QueryFirstOrDefaultAsync("""
            WITH due AS (
              SELECT b.id,b.status,s.reference FROM bookings b JOIN cases c ON c.workspace_id=b.workspace_id AND c.id=b.case_id
              JOIN shipments s ON s.workspace_id=c.workspace_id AND s.id=c.shipment_id
              JOIN workspaces w ON w.id=c.workspace_id LEFT JOIN tasks t ON t.id=b.approval_id
              WHERE b.status IN ('pending','submitting') AND (b.status='submitting' OR
                (c.resolved_at IS NULL AND c.review_reason='access' AND
                (NOT b.automated OR (EXISTS(SELECT FROM accounts a WHERE a.workspace_id=c.workspace_id AND a.id::text=c.owner AND NOT a.suspended AND 'book'=ANY(a.permissions)) AND b.assignment=c.assignment)) AND
                (b.approval_id IS NULL OR (t.status='used' AND t.expires_at>w.clock_at AND t.slot=b.slot))))
              ORDER BY b.due_at LIMIT 1 FOR UPDATE OF b,c SKIP LOCKED)
            UPDATE bookings b SET status='submitting' FROM due WHERE b.id=due.id RETURNING b.*,due.reference,due.status AS prior
            """);
        if (work == null) return;
        using var client = clients.CreateClient("internal");
        Guid id = work.id;
        Confirmation? receipt = null;
        try
        {
            using var request = Courier.BookingOperation(Partner, id, (string)work.slot, (string)work.prior);
            using var response = await client.SendAsync(request);
            if (response.IsSuccessStatusCode) receipt = await response.Content.ReadFromJsonAsync<Confirmation>(Wire.Json);
            if (receipt?.ConfirmationId == Guid.Empty) receipt = null;
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException or JsonException)
        {
            if (work.prior == "pending") return;
        }
        await db.OpenAsync();
        await using var tx = await db.BeginTransactionAsync();
        await Lock();
        Parcel p = await Get(SystemActor, (string)work.reference, true);
        if (await db.ExecuteAsync("UPDATE bookings SET status=@status,confirmation=@confirmation WHERE id=@id AND status='submitting'",
            new { id, status = receipt == null ? "uncertain" : "confirmed", confirmation = receipt?.ConfirmationId }) != 1) return;
        await Bump(p);
        if (receipt == null || !Policy.ConfirmationApplies(p, (Guid)work.evidence_id, (long)work.assignment))
            await Record(p, "Courier", receipt == null ? "Booking uncertain. Reconcile with courier." : "Courier accepted booking before the case changed. Check with depot.", true);
        else
        {
            await db.ExecuteAsync("""
                UPDATE cases SET review_reason=NULL WHERE workspace_id=@Workspace AND id=@Id;
                UPDATE shipments SET eta=@eta,scan_status='out_for_delivery' WHERE workspace_id=@Workspace AND id=@Shipment
                """, new { p.Workspace, p.Id, p.Shipment, eta = (DateTime)work.due_at });
            await Record(p, "Courier", $"Redelivery confirmed for {((DateTime)work.due_at):ddd dd MMM}, 09:00–12:00 London.");
            await Event(p, "booking.confirmed", SystemActor, id);
        }
        await tx.CommitAsync();
    }
}
