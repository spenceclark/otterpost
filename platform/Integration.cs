using static Problem;
using System.Net.Http.Headers;

public record Eligible(Guid WorkspaceId, Guid CaseId, string Reference, long Assignment, long CaseVersion, DateTime ClockAt, DateTime OpenedAt);
public record Assigned(Guid WorkspaceId, Guid CaseId, long Assignment, Parcel Parcel, Guid? RequestEvent, string? Finding, string[] Actions, string[] DeliveryOptions);

public sealed partial class Desk
{
    static Actor Otto => new(Workspace, null, "Otto", "otto");
    static readonly ActivitySource Tracer = new("OtterPost");
    static void Authenticate(HttpContext ctx)
    {
        Require(Wire.Equal(ctx.Request.Headers.Authorization.ToString(), "Bearer " + Wire.Key("service")), "Service credentials required.", 401);
    }
    static void Integration(WebApplication app)
    {
        app.MapGet("/api/v1/cases", async (HttpContext ctx, Desk d) =>
        {
            Authenticate(ctx);
            return await d.EligibleCases();
        });
        app.MapGet("/api/v1/cases/{reference}", async (string reference, HttpContext ctx, Desk d) =>
        {
            Authenticate(ctx);
            return await d.AssignedCase(reference);
        });
        app.MapGet("/api/dispatch/parcels/{reference}/traces/{trace_id:guid}", async (string reference, Guid trace_id, HttpContext ctx, Desk d, NpgsqlConnection conn) =>
        {
            var actor = await Sessions.Identify(ctx, conn, "operator");
            var p = await d.Snapshot(actor, reference);
            Require(p.Timeline.Any(t => t.TraceId == trace_id), "Trace not found.", 404);
            var url = await d.Agent().GetStringAsync($"traces/{trace_id}");
            Require(url.StartsWith("https://") && url.Contains(trace_id.ToString()), "Trace unavailable.", 503);
            ctx.Response.Headers["Referrer-Policy"] = "no-referrer";
            return Results.Redirect(url, preserveMethod: true);
        });
    }
    async Task<Eligible[]> EligibleCases()
    {
        if (!Enabled) return [];
        return (await db.QueryAsync<Eligible>("""
            SELECT c.workspace_id,c.id AS case_id,s.reference,c.assignment,c.control_version AS case_version,
            w.clock_at,o.occurred_at AS opened_at FROM cases c
            JOIN shipments s ON s.workspace_id=c.workspace_id AND s.id=c.shipment_id
            JOIN workspaces w ON w.id=c.workspace_id
            JOIN timeline o ON o.workspace_id=c.workspace_id AND o.case_id=c.id AND o.sequence=1
            JOIN tracking t ON t.workspace_id=c.workspace_id AND t.shipment_id=c.shipment_id
            WHERE c.workspace_id=@Workspace AND c.owner='otto' AND c.resolved_at IS NULL
            AND NOT w.paused AND t.next_poll_at>w.clock_at
            """, Otto)).ToArray();
    }
    async Task<Assigned> AssignedCase(string reference)
    {
        await db.OpenAsync();
        await using var tx = await db.BeginTransactionAsync(System.Data.IsolationLevel.RepeatableRead);
        var p = await Get(Otto, reference);
        Require(p.AutomationEnabled && p.Owner == "otto" && p.DeliveredAt == null, "No active assignment.", 404);
        p.CustomerName = "Customer";
        p.Timeline = (await db.QueryAsync<Entry>("""
            SELECT sequence,occurred_at,CASE WHEN source IN ('Otto','Depot','Courier','Simulated SMS','Twilio SMS','SMS status') THEN source ELSE 'Participant' END AS source,body
            FROM timeline WHERE workspace_id=@Workspace AND case_id=@Id AND audience='shared'
            ORDER BY sequence DESC LIMIT 12
            """, p)).Reverse().ToList();
        List<string> actions = ["reply", "review"];
        if (p.SmsConsent && p.SmsEnrolled && !p.SmsOptedOut && p.SmsMode != "disabled" && p.SmsEnrollment == Sms.EnrollmentId)
        {
            if (p.CanPlan) actions.Add("schedule");
            if (p.Status == "scheduled" && p.FiredAt != null) actions.Add("send");
        }
        var options = Policy.DeliveryOptions(p, automated: true);
        if (Policy.CanAssist(p)) actions.Add("assist");
        if (options.Length > 0) actions.Add("book");
        return new(p.Workspace, p.Id, p.Assignment, p, p.RequestEvent, p.Finding, actions.ToArray(), options);
    }
    HttpClient Agent()
    {
        var http = clients.CreateClient("internal");
        http.BaseAddress = new Uri("http://otto:8000/");
        http.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", Wire.Key("events"));
        return http;
    }
    public async Task Publish()
    {
        if (!Enabled) return;
        // A renewable sender is unnecessary. Claim for longer than the HTTP
        // deadline, then let a missed acknowledgement produce an identical retry.
        var ev = await db.QueryFirstOrDefaultAsync("""
            WITH due AS (
              SELECT e.id, (c.owner='otto' AND c.assignment=e.assignment AND c.resolved_at IS NULL) AS assigned FROM events e JOIN cases c ON (c.workspace_id,c.id)=(e.workspace_id,e.case_id) JOIN workspaces w ON w.id=e.workspace_id
              WHERE e.acknowledged_at IS NULL AND e.retry_at<=now() AND NOT w.paused
              AND NOT EXISTS(SELECT FROM events older WHERE older.workspace_id=e.workspace_id
                AND older.case_id=e.case_id AND older.sequence<e.sequence AND older.acknowledged_at IS NULL)
              ORDER BY e.retry_at LIMIT 1 FOR UPDATE OF e SKIP LOCKED)
            UPDATE events e SET attempts=attempts+1,retry_at=now()+interval '8 seconds' FROM due WHERE due.id=e.id
            RETURNING e.id AS event_id,e.workspace_id,e.case_id,e.reference,e.case_version,e.assignment,e.event_type,e.sequence,
              e.actor_kind,e.actor_id,e.causation_id,e.occurred_at,
              CASE WHEN due.assigned OR e.event_type IN ('sms.receipt','operator.feedback') THEN e.payload::text ELSE '{}' END AS data,e.attempts
            """);
        if (ev == null) return;
        Guid id = ev.event_id;
        using var span = Tracer.StartActivity("deliver event");
        span?.SetTag("event.id", id.ToString());
        span?.SetTag("case.id", ((Guid)ev.case_id).ToString());
        var envelope = new
        {
            schema_version = 1,
            source = "platform",
            event_id = id,
            ev.workspace_id,
            ev.case_id,
            ev.reference,
            ev.case_version,
            ev.assignment,
            ev.event_type,
            ev.sequence,
            ev.actor_kind,
            ev.actor_id,
            ev.causation_id,
            ev.occurred_at,
            correlation_id = ev.case_id,
            payload = JsonSerializer.Deserialize<JsonElement>((string)ev.data)
        };
        var ack = false;
        try
        {
            using var http = Agent();
            using var response = await http.PostAsJsonAsync("events", envelope, Wire.Json);
            ack = response.IsSuccessStatusCode;
        }
        catch (Exception e) when (e is HttpRequestException or TaskCanceledException) { }
        // Publish a private stream entry on the transition, never on every retry.
        if ((ev.attempts == 3 && !ack) || (ev.attempts > 3 && ack))
        {
            await db.OpenAsync();
            await using var tx = await db.BeginTransactionAsync();
            await Lock();
            var parcel = await Get(SystemActor, (string)ev.reference, true);
            if (parcel.Id == ev.case_id && parcel.Assignment == ev.assignment)
                await Record(parcel, "Event delivery", ack ? "Otto acknowledged the delayed event." : "Otto has not acknowledged the event. Retrying.", true);
            await tx.CommitAsync();
        }
        await db.ExecuteAsync("""
            UPDATE events SET acknowledged_at=CASE WHEN @ack THEN now() END,
            retry_at=now()+least(10,power(2,least(attempts-1,4)))*interval '1 second' WHERE id=@id AND acknowledged_at IS NULL
            """, new { id, ack });
    }
}
