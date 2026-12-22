using static Problem;

public record Scan(Guid EventId, string Reference, DateTime OccurredAt, string Status);
public record Observation(long Cursor, Scan Scan);
public record BookingRequest(Guid Id, string Slot);
public record Confirmation(Guid ConfirmationId);

public static class Courier
{
    // Only the worker that fenced a fresh pending operation may submit it.
    // Recovery and operator reconciliation must use the original operation ID.
    public static HttpRequestMessage BookingOperation(string partner, Guid id, string slot, string prior) => prior switch
    {
        "pending" => new(HttpMethod.Post, partner + "/bookings")
            { Content = JsonContent.Create(new BookingRequest(id, slot), options: Wire.Json) },
        "submitting" => new(HttpMethod.Get, $"{partner}/bookings/{id}"),
        _ => throw new InvalidOperationException("Invalid booking state.")
    };

    public static bool Verified(string key, string stamp, string supplied, byte[] body, long now) =>
        stamp.Length == 10 && long.TryParse(stamp, out var sent) && Math.Abs(now - sent) <= 300 &&
        Wire.Equal(supplied, Convert.ToHexStringLower(HMACSHA256.HashData(Encoding.UTF8.GetBytes(key),
            (byte[])[.. Encoding.ASCII.GetBytes(stamp + "."), .. body])));

    // The isolated simulator has its own database login and no published port.
    public static void Map(WebApplication app)
    {
        app.MapGet("/tracking/{workspace:guid}/{shipment:guid}", async (NpgsqlConnection db, Guid workspace, Guid shipment, long after, DateTime asOf) =>
        {
            var row = await db.QuerySingleOrDefaultAsync("SELECT revision,scan::text AS scan,offline,available_at FROM partner_feed WHERE workspace_id=@workspace AND shipment_id=@shipment", new { workspace, shipment });
            if (row == null) return Results.NoContent();
            if (row.offline) return Results.StatusCode(503);
            if (row.revision <= after || row.available_at != null && row.available_at > asOf) return Results.NoContent();
            return Results.Json(new { cursor = row.revision, scan = JsonSerializer.Deserialize<Scan>((string)row.scan, Wire.Json) });
        });
        app.MapPost("/bookings", async (NpgsqlConnection db, BookingRequest x) =>
        {
            await db.ExecuteAsync("INSERT INTO courier_receipts(id,slot) VALUES(@Id,@Slot) ON CONFLICT DO NOTHING", x);
            return new Confirmation(await db.QuerySingleAsync<Guid>("SELECT confirmation FROM courier_receipts WHERE id=@Id AND slot=@Slot", x));
        });
        app.MapGet("/bookings/{id:guid}", async (NpgsqlConnection db, Guid id) =>
            await db.ExecuteScalarAsync<Guid?>("SELECT confirmation FROM courier_receipts WHERE id=@id", new { id }) is Guid found
             ? Results.Ok(new Confirmation(found)) : Results.NotFound());
    }
}

public sealed partial class Desk
{
    async Task<object> Webhook(HttpContext ctx)
    {
        var key = config["COURIER_WEBHOOK_SECRET"];
        Require(key?.Length >= 32, "Depot webhook disabled.", 503);
        var bytes = new byte[4097];
        int length = await ctx.Request.Body.ReadAtLeastAsync(bytes, bytes.Length, false);
        Require(length <= 4096, "Scan too large.", 413);
        var body = bytes[..length];
        Require(Courier.Verified(key!, ctx.Request.Headers["X-OtterPost-Timestamp"].ToString(),
            ctx.Request.Headers["X-OtterPost-Signature"].ToString(), body, DateTimeOffset.UtcNow.ToUnixTimeSeconds()), "Invalid signature.", 401);
        Scan scan;
        try { scan = JsonSerializer.Deserialize<Scan>(body, Wire.Json) ?? throw new JsonException(); }
        catch (JsonException) { throw new Problem(422, "Invalid scan."); }
        await db.OpenAsync();
        await using var tx = await db.BeginTransactionAsync();
        await Lock();
        var outcome = await Ingest(await Get(SystemActor, scan.Reference, true), scan, "depot");
        await tx.CommitAsync();
        return new { outcome };
    }
    async Task<string> Ingest(Parcel p, Scan scan, string source)
    {
        Require(scan.EventId != Guid.Empty && scan.Reference == p.Reference && scan.OccurredAt.Kind == DateTimeKind.Utc
            && scan.Status is "out_for_delivery" or "attempt_failed" or "delivered", "Invalid scan.", 422);
        Require(scan.OccurredAt <= p.ClockAt, "Future scan.");
        var latest = p.ScanAt ?? await db.ExecuteScalarAsync<DateTime>("SELECT occurred_at FROM timeline WHERE workspace_id=@Workspace AND case_id=@Id AND sequence=1", p);
        var outcome = scan.OccurredAt < latest ? "stale" : scan.Status == p.ScanStatus ? "unchanged" :
            p.DeliveredAt != null || p.ScanAt == scan.OccurredAt ? "conflict" : "applied";
        var duplicates = await db.ExecuteScalarAsync<int?>("""
            INSERT INTO courier_scans AS old(workspace_id,case_id,source,event_id,status,occurred_at,outcome)
            VALUES(@Workspace,@Id,@source,@EventId,@Status,@OccurredAt,@outcome)
            ON CONFLICT(workspace_id,source,event_id) DO UPDATE SET duplicates=old.duplicates+1
            WHERE (old.case_id,old.status,old.occurred_at)=(excluded.case_id,excluded.status,excluded.occurred_at)
            RETURNING duplicates
            """, new { p.Workspace, p.Id, source, scan.EventId, scan.Status, scan.OccurredAt, outcome });
        Require(duplicates != null, "Scan ID reused.");
        if (duplicates > 0) return "duplicate";
        string label = source == "depot" ? "Depot" : "Last-mile partner";
        if (outcome == "stale") { await Record(p, label, "Older scan ignored. Newer tracking evidence is available.", true); return outcome; }
        if (outcome == "unchanged" && source == "partner") return outcome;
        bool delivered = scan.Status == "delivered", failed = scan.Status == "attempt_failed";
        if (outcome != "conflict")
        {
            await db.ExecuteAsync("""
                UPDATE shipments SET scan_at=@OccurredAt,scan_status=@Status,
                delivered_at=CASE WHEN @delivered THEN coalesce(delivered_at,@OccurredAt) ELSE delivered_at END
                WHERE workspace_id=@Workspace AND id=@Shipment
                """, new { scan.Status, scan.OccurredAt, delivered, p.Workspace, p.Shipment });
            if (outcome == "unchanged") { await Record(p, label, "Tracking status unchanged. No action needed.", true); return outcome; }
        }
        await Bump(p);
        await db.ExecuteAsync("""
            UPDATE cases SET review_reason=@reason,resolved_at=CASE WHEN @resolve THEN @OccurredAt ELSE resolved_at END
            WHERE workspace_id=@Workspace AND id=@Id;
            UPDATE tasks SET status='superseded' WHERE workspace_id=@Workspace AND case_id=@Id AND status IN ('open','claimed','approved','completed');
            UPDATE bookings SET status='suppressed' WHERE workspace_id=@Workspace AND case_id=@Id AND status='pending';
            UPDATE events SET handled=true WHERE workspace_id=@Workspace AND case_id=@Id AND @resolve
            """, new { p.Workspace, p.Id, reason = outcome == "conflict" ? "conflict" : failed ? "access" : null, resolve = outcome == "applied" && delivered, scan.OccurredAt });
        if (outcome == "conflict")
        {
            await Record(p, label, "Conflicting delivery evidence. Dispatch review required.", true);
            if (p.DeliveredAt == null) await Record(p, "Courier", "Dispatch needs to confirm the delivery status.");
        }
        else if (delivered)
            await Record(p, source == "partner" ? label : "Courier", source == "partner" ? "Delivery confirmed by the last-mile partner." : "Delivery confirmed by the driver.");
        else await Record(p, label, failed ? "The driver couldn’t complete delivery. Dispatch needs to check access." : "Your parcel is back out for delivery.");
        await Cancel(p, "Tracking changed. The delay text has been cancelled.");
        await Event(p, source == "partner" ? "tracking.changed" : "courier.scan", SystemActor, scan.EventId, new { scan.Status, outcome });
        return outcome;
    }
}
