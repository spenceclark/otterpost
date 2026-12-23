using static Problem;

public sealed partial class Desk
{
    public static bool Allowed(Actor actor, string action) => actor.Role switch
    {
        "customer" => action is "customer.message" or "subscribe" or "cancel" or "sms_reply" or "sms_stop" or "sms_select",
        "service" => actor.Permissions!.Contains(action == "note" ? "notes" : action) &&
            action is "reply" or "schedule" or "send" or "assist" or "book" or "premium" or "note" or "cancel",
        "operator" => action is "reply" or "schedule" or "cancel" or "send" or "release_sms" or "takeover" or "assign"
            or "suspend" or "resume" or "claim" or "complete" or "book" or "premium" or "approve" or "reject" or "note"
            or "assist" or "late_finding" or "reconcile" or "reopen_dispute" or "resolve_dispute",
        _ => false
    };

    static void Integration(WebApplication app)
    {
        app.MapGet("/api/v1/cases", async (HttpContext ctx, NpgsqlConnection db, int offset = 0, int limit = 50) =>
        {
            var a = await Principals.Identify(ctx, db);
            Require(a.Role == "operator" || a.Role == "service" && a.Permissions!.Contains("read"), "Access denied.", 403);
            Require(offset >= 0 && limit is > 0 and <= 100, "Invalid page.", 422);
            return await db.QueryAsync("""
                SELECT c.workspace_id,c.id AS case_id,s.reference,c.assignment,c.control_version AS case_version,
                  w.clock_at,o.occurred_at AS opened_at,t.next_poll_at>w.clock_at AS polled
                FROM cases c JOIN shipments s ON (s.workspace_id,s.id)=(c.workspace_id,c.shipment_id)
                JOIN workspaces w ON w.id=c.workspace_id
                JOIN timeline o ON o.workspace_id=c.workspace_id AND o.case_id=c.id AND o.sequence=1
                JOIN tracking t ON t.workspace_id=c.workspace_id AND t.shipment_id=c.shipment_id
                WHERE c.workspace_id=@Workspace AND (@Role='operator' OR (c.owner=@Id::text AND c.resolved_at IS NULL))
                ORDER BY c.id OFFSET @offset LIMIT @limit
                """, new { a.Workspace, a.Role, a.Id, offset, limit });
        });
        app.MapGet("/api/v1/cases/{reference}", async (string reference, HttpContext ctx, Desk d, NpgsqlConnection db) =>
        {
            var a = await Principals.Identify(ctx, db);
            var p = await d.Snapshot(a, reference);
            if (a.Role == "customer") return Results.Json(new { parcel = p });
            return Results.Json(new
            {
                p.Workspace,
                case_id = p.Id,
                p.Assignment,
                parcel = p,
                p.ConsentId,
                p.CommitmentId,
                p.Finding,
                delivery_id = p.Shipment,
                p.CustomerId,
                p.PromiseOperation,
                slots = Policy.DeliveryOptions(p, a.Role == "service"),
                can_assist = Policy.CanAssist(p),
                consent_current = p.SmsEnrolled && p.SmsEnrollment == d.Sms.EnrollmentId,
                permissions = a.Permissions
            });
        });
        app.MapGet("/api/v1/services/{id:guid}", async (Guid id, HttpContext ctx, NpgsqlConnection db) =>
        {
            var a = await Principals.Identify(ctx, db, "operator");
            return await db.QuerySingleOrDefaultAsync("SELECT id,display_name,suspended FROM accounts WHERE workspace_id=@Workspace AND role='service' AND id=@id",
                new { a.Workspace, id }) ?? throw new Problem(404, "Unknown principal.");
        });
        app.MapPost("/api/v1/cases/{reference}/actions", async (string reference, HttpContext ctx, Desk d, NpgsqlConnection db, Input x) =>
        {
            var a = await Principals.Identify(ctx, db);
            Require(Allowed(a, x.Action ?? ""), "Action denied.", 403);
            return Results.Json(await d.Execute(a, reference, x), statusCode: x.Action == "book" ? 202 : 200);
        }).Produces<Receipt>().Produces<Receipt>(202);
        app.MapGet("/api/v1/cases/{reference}/notes", async (string reference, HttpContext ctx, Desk d, NpgsqlConnection db) =>
        {
            var a = await Principals.Identify(ctx, db);
            Require(Allowed(a, "note"), "Notes denied.", 403);
            await db.OpenAsync();
            await using var tx = await db.BeginTransactionAsync(System.Data.IsolationLevel.RepeatableRead);
            return await d.Notes(await d.Get(a, reference), a.Role == "operator");
        });
        // Only the local simulation host enables this private fixture surface.
        if (app.Configuration["FIXTURES"] == "true" && app.Configuration["APP_ENV"] == "local")
            app.MapPost("/fixtures/{reference}", async (string reference, HttpContext ctx, Desk d, NpgsqlConnection db, Input x) =>
            {
                var a = await Principals.Identify(ctx, db, "operator");
                Require(x.Action is "depot_failed" or "depot_delivered" or "partner_delivered" or "advance" or "advance_and_deliver" or "replay", "Unknown fixture.", 403);
                return await d.Execute(a, reference, x);
            }).ExcludeFromDescription();
    }

    const string LinkedNotes = """
        FROM notes n JOIN accounts a ON a.workspace_id=n.workspace_id AND a.id=n.author
        WHERE n.workspace_id=@Workspace AND (n.visibility='internal' OR @staff)
          AND (n.scope='case' AND n.subject=@Id OR n.scope='customer' AND n.subject=@CustomerId
               OR n.scope='delivery' AND n.subject=@Shipment)
        """;
    async Task<IEnumerable<dynamic>> Notes(Parcel p, bool staff) =>
        await db.QueryAsync("""
            SELECT n.*,a.display_name AS author_name, (n.expires_at IS NULL OR n.expires_at>@ClockAt)
              AND NOT EXISTS(SELECT FROM notes c WHERE c.supersedes=n.id) AS current
            """ + " " + LinkedNotes + " ORDER BY n.created_at,n.id", new { p.Workspace, p.Id, p.CustomerId, p.Shipment, p.ClockAt, staff });

    async Task AppendNote(Parcel p, Actor actor, Input x, Guid r, string body)
    {
        var staff = actor.Role == "operator";
        var scope = x.Scope ?? "case";
        var visibility = x.Visibility ?? "staff";
        Guid subject = scope switch
        {
            "case" => p.Id,
            "customer" => p.CustomerId,
            "delivery" => p.Shipment,
            _ => throw new Problem(422, "Invalid subject.")
        };
        Require((scope == "case" && x.Subject == null || x.Subject == subject)
            && (visibility == "internal" || visibility == "staff" && staff), "Note access denied.", 403);
        Require(x.ExpiresAt == null || x.ExpiresAt > p.ClockAt, "Invalid expiry.", 422);
        if (x.EvidenceId != null) Require(x.EvidenceId == p.EvidenceId || x.EvidenceId == p.ConsentId, "Evidence changed.");
        if (x.Supersedes != null)
            Require(await db.ExecuteScalarAsync<bool>("SELECT EXISTS(SELECT 1 " + LinkedNotes + " " + """
                  AND n.scope=@scope AND n.visibility=@visibility AND n.id=@Supersedes
                  AND NOT EXISTS(SELECT FROM notes c WHERE c.supersedes=n.id))
                """, new { p.Workspace, p.Id, p.CustomerId, p.Shipment, staff, scope, visibility, x.Supersedes }));
        await db.ExecuteAsync("""
            INSERT INTO notes(id,workspace_id,case_id,author,subject,scope,visibility,body,verified,evidence_id,created_at,expires_at,supersedes)
            VALUES(@r,@Workspace,@Id,@author,@subject,@scope,@visibility,@body,@Verified,@EvidenceId,@ClockAt,@ExpiresAt,@Supersedes)
            """, new { r, p.Workspace, p.Id, author = actor.Id, subject, scope, visibility, body, x.Verified, x.EvidenceId, p.ClockAt, x.ExpiresAt, x.Supersedes });
        await Record(p, (visibility == "staff" ? "Private note · " : "Internal note · ") + actor.Name, body, true, r);
    }

    public async Task Publish()
    {
        var ev = await db.QueryFirstOrDefaultAsync("""
            WITH due AS (
              SELECT d.subscriber,d.event_id FROM deliveries d JOIN events e ON e.id=d.event_id
              WHERE d.acknowledged_at IS NULL AND d.retry_at<=now() AND NOT EXISTS(
                SELECT FROM deliveries old JOIN events prev ON prev.id=old.event_id
                WHERE old.subscriber=d.subscriber AND old.acknowledged_at IS NULL
                AND prev.case_id=e.case_id AND prev.sequence<e.sequence)
              ORDER BY d.retry_at LIMIT 1 FOR UPDATE OF d SKIP LOCKED)
            UPDATE deliveries d SET attempts=attempts+1,retry_at=now()+interval '8 seconds'
            FROM due JOIN subscriptions s ON s.id=due.subscriber JOIN events e ON e.id=due.event_id
            JOIN cases c ON c.workspace_id=e.workspace_id AND c.id=e.case_id
            JOIN accounts a ON a.workspace_id=s.workspace_id AND a.id=s.principal
            WHERE d.event_id=due.event_id AND d.subscriber=due.subscriber
            RETURNING s.id AS subscriber,s.endpoint,s.signing_key,e.id AS event_id,
              NOT a.suspended AND (a.role='operator' OR (c.owner=a.id::text AND c.assignment=e.assignment AND 'read'=ANY(a.permissions))) AS allowed,
              (to_jsonb(e)-'id'||jsonb_build_object('event_id',e.id,'schema_version',1))::text AS envelope
            """);
        if (ev == null) return;
        bool ack = !ev.allowed;
        if (!ack)
        {
            var bytes = Encoding.UTF8.GetBytes((string)ev.envelope);
            var stamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            using var req = new HttpRequestMessage(HttpMethod.Post, (string)ev.endpoint) { Content = new ByteArrayContent(bytes) };
            req.Content.Headers.ContentType = new("application/json");
            req.Headers.Add("X-Timestamp", stamp);
            req.Headers.Add("X-Signature", Convert.ToHexStringLower(HMACSHA256.HashData(
                Encoding.UTF8.GetBytes((string)ev.signing_key), (byte[])[.. Encoding.ASCII.GetBytes(stamp + "."), .. bytes])));
            try
            {
                using var response = await clients.CreateClient("internal").SendAsync(req);
                ack = response.IsSuccessStatusCode;
            }
            catch (Exception e) when (e is HttpRequestException or TaskCanceledException) { }
        }
        await db.ExecuteAsync("""
            UPDATE deliveries SET acknowledged_at=CASE WHEN @ack THEN now() END,
            retry_at=now()+least(30,power(2,least(attempts-1,5)))*interval '1 second'
            WHERE subscriber=@subscriber AND event_id=@id AND acknowledged_at IS NULL
            """, new { ack, subscriber = (Guid)ev.subscriber, id = (Guid)ev.event_id });
    }
}
