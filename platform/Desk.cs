using static Problem;

public record Input(Guid RequestId, string? Action = null, long? ExpectedVersion = null, string? Body = null,
    DateTime? DueAt = null, Guid? EvidenceId = null, string? Slot = null, Guid? ApprovalId = null,
    Guid? TraceId = null, Guid[]? Events = null, long? Generation = null, string? InterruptId = null,
    // Omit absent fields so receipt hashes from existing typed commands remain replayable.
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] long? DecisionSequence = null,
    [property: JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] string? Rating = null);
public record TextInput(Guid RequestId, string Body);
public record Receipt(Guid RequestId, Guid ReceiptId, long Version, string Status);
public record TaskDetail(string Question, string Evidence, string Checks, string NextAction);
public class Entry
{
    public long Sequence { get; set; }
    public DateTime OccurredAt { get; set; }
    public string Source { get; set; } = "";
    public string Body { get; set; } = "";
    public Guid? TraceId { get; set; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public string? Audience { get; set; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public bool? CanRate { get; set; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public string? Rating { get; set; }
}
public class Parcel
{
    [JsonIgnore] public Guid Workspace { get; set; }
    [JsonIgnore] public Guid Id { get; set; }
    [JsonIgnore] public Guid Shipment { get; set; }
    [JsonIgnore] public Guid CustomerId { get; set; }
    [JsonIgnore] public string SmsEnrollment { get; set; } = "";
    [JsonIgnore] public string? SmsChannel { get; set; }
    [JsonIgnore] public bool SmsEnrolled { get; set; }
    [JsonIgnore] public Guid? RequestEvent { get; set; }
    [JsonIgnore] public Guid? PromiseTrace { get; set; }
    [JsonIgnore] public long Assignment { get; set; }
    [JsonIgnore] public DateTime? ResolvedAt { get; set; }
    public string Reference { get; set; } = "";
    public string CustomerName { get; set; } = "";
    public long ControlVersion { get; set; }
    public string Owner { get; set; } = "";
    public DateTime ClockAt { get; set; }
    public DateTime Eta { get; set; }
    public DateTime? DeliveredAt { get; set; }
    public bool DisputeOpen { get; set; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public DateTime? DisputeResolvedAt { get; set; }
    public string ScanStatus { get; set; } = "";
    public DateTime? ScanAt { get; set; }
    public bool TrackingUncertain { get; set; }
    public bool SmsConsent { get; set; }
    public string SmsMode { get; set; } = "simulated";
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public string? SmsContact { get; set; }
    public string? SmsStatus { get; set; }
    public bool SmsOptedOut { get; set; }
    public bool SmsClarification { get; set; }
    public bool CanReleaseSms { get; set; }
    public DateTime? DueAt { get; set; }
    public string? Status { get; set; }
    public DateTime? FiredAt { get; set; }
    public long Generation { get; set; }
    public bool CanRequestDelay => !SmsConsent && CanPlan && Minutes.Any(Eligible);
    public bool CanPlan => SmsEnrolled && !SmsOptedOut && SmsMode != "disabled" && DeliveredAt == null
        && ScanStatus == "out_for_delivery" && !TrackingUncertain && Status is null or "cancelled";
    public static readonly int[] Minutes = [15, 30, 45, 60];
    public bool Eligible(int m) => Eta.AddMinutes(m) >= ClockAt.AddMinutes(5) && Eta.AddMinutes(m) <= ClockAt.AddDays(7);
    public long PendingMessages { get; set; }
    public bool Paused { get; set; }
    public bool AutomationEnabled { get; set; }
    public bool Stalled { get; set; }
    public string? ReviewReason { get; set; }
    public bool Failed { get; set; }
    public bool Fresh { get; set; }
    public string? TaskStatus { get; set; }
    public Guid? TaskId { get; set; }
    public string? TaskKind { get; set; }
    public DateTime? TaskExpiry { get; set; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public DateTime? TaskEscalatedAt { get; set; }
    public Guid? EvidenceId { get; set; }
    [JsonIgnore] public string? Finding { get; set; }
    [JsonIgnore] public bool PremiumDeclined { get; set; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public TaskDetail? TaskDetail { get; set; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public Guid? SupersededTaskId { get; set; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public Guid? BookingId { get; set; }
    public string? BookingStatus { get; set; }
    public Guid? Confirmation { get; set; }
    public List<Entry> Timeline { get; set; } = [];
}
public record QueueItem(string Reference, string CustomerName, string Owner, string State, string NextAction, DateTime? Deadline);

public sealed partial class Desk(NpgsqlConnection db, IConfiguration config, IHttpClientFactory clients)
{
    public static readonly Guid Workspace = Guid.Parse("10000000-0000-4000-8000-000000000001");
    bool Enabled => config["OTTO_ENABLED"] == "true";
    const string Query = """
        SELECT c.workspace_id AS workspace,c.id,c.shipment_id AS shipment,c.control_version,c.owner,c.assignment,
          c.request_event,c.sms_consent,c.review_reason,c.dispute_open,c.dispute_resolved_at,c.resolved_at,
          w.clock_at,w.paused,s.reference,s.eta,s.scan_at,
          s.customer_id,c.sms_enrollment,o.status AS sms_status,o.channel AS sms_channel,
          EXISTS(SELECT FROM sms_optouts so WHERE so.workspace_id=c.workspace_id AND so.customer_id=s.customer_id) AS sms_opted_out,
          s.scan_status,s.delivered_at,a.display_name AS customer_name,f.status,f.due_at,f.fired_at,
          coalesce(f.generation,0) AS generation,f.trace_id AS promise_trace,
          coalesce(c.review_reason='conflict' AND s.delivered_at IS NULL,false) AS tracking_uncertain,
          t.failures>=3 OR c.automation_failed AS failed,t.next_poll_at>w.clock_at AND t.failures=0 AS fresh,
          (SELECT count(*) FROM events e WHERE e.case_id=c.id AND e.workspace_id=c.workspace_id
            AND e.event_type='customer.message' AND NOT handled AND e.assignment=c.assignment) AS pending_messages,
          EXISTS(SELECT FROM events e WHERE e.workspace_id=c.workspace_id AND e.case_id=c.id
            AND e.acknowledged_at IS NULL AND e.attempts>=3 AND e.assignment=c.assignment) AS stalled,
          h.id AS task_id,h.kind AS task_kind,h.status AS task_status,h.expires_at AS task_expiry,
          CASE WHEN @Role='operator' THEN h.escalated_at END AS task_escalated_at,
          e.id AS evidence_id,e.finding,
          EXISTS(SELECT FROM tasks WHERE workspace_id=c.workspace_id AND case_id=c.id AND kind='premium'
            AND version>e.version AND status IN ('rejected','expired','superseded')) AS premium_declined,
          CASE WHEN @Role='operator' THEN (SELECT id FROM tasks WHERE workspace_id=c.workspace_id AND case_id=c.id
            AND assignee=@Id AND status='superseded' AND kind='access' AND finding IS NULL
            ORDER BY version DESC LIMIT 1) END AS superseded_task_id,
          CASE WHEN @Role='operator' THEN b.id END AS booking_id,
          b.status AS booking_status,b.confirmation
        FROM cases c JOIN workspaces w ON w.id=c.workspace_id
        JOIN shipments s ON (s.workspace_id,s.id)=(c.workspace_id,c.shipment_id)
        JOIN tracking t ON (t.workspace_id,t.shipment_id)=(s.workspace_id,s.id)
        JOIN accounts a ON (a.workspace_id,a.id)=(s.workspace_id,s.customer_id)
        LEFT JOIN commitments f ON (f.workspace_id,f.case_id)=(c.workspace_id,c.id)
        LEFT JOIN sms_outbox o ON (o.workspace_id,o.commitment_id,o.generation)=(f.workspace_id,f.id,f.generation)
        LEFT JOIN tasks h ON h.workspace_id=c.workspace_id AND h.case_id=c.id AND h.status IN ('open','claimed','approved')
        LEFT JOIN LATERAL (SELECT id,finding,version FROM tasks WHERE workspace_id=c.workspace_id AND case_id=c.id
          AND status='completed' AND kind='access'
          AND NOT EXISTS(SELECT FROM bookings WHERE evidence_id=tasks.id AND status='suppressed')
          ORDER BY version DESC LIMIT 1) e ON true
        LEFT JOIN LATERAL (SELECT b.id,b.status,b.confirmation FROM bookings b JOIN tasks proof ON proof.id=b.evidence_id
          WHERE b.workspace_id=c.workspace_id AND b.case_id=c.id ORDER BY proof.version DESC LIMIT 1) b ON true
        WHERE c.workspace_id=@Workspace AND (@Role!='customer' OR s.customer_id=@Id) AND c.issue='missed_delivery'
        """;
    async Task<Parcel> Get(Actor actor, string reference, bool write = false)
    {
        var p = await db.QueryFirstOrDefaultAsync<Parcel>(Query + " AND s.reference=@reference ORDER BY c.resolved_at DESC NULLS FIRST,c.id DESC LIMIT 1" + (write ? " FOR UPDATE OF c" : ""), new { actor.Workspace, actor.Role, actor.Id, reference }) ?? throw new Problem(404, "Parcel not found.");
        p.AutomationEnabled = Enabled && !p.Paused;
        p.SmsMode = Sms.Mode;
        p.SmsEnrolled = Sms.Mode == "simulated" || p.CustomerId == Sms.CustomerId;
        return p;
    }
    async Task<Parcel> Snapshot(Actor actor, string reference)
    {
        await db.OpenAsync();
        await using var tx = await db.BeginTransactionAsync(System.Data.IsolationLevel.RepeatableRead);
        var p = await Get(actor, reference);
        var staff = actor.Role == "operator";
        if (p.SmsEnrolled)
        {
            // Sam's two fixtures share the same simulated phone.
            p.SmsContact = Sms.Mode == "simulated" && p.CustomerId == Guid.Parse("20000000-0000-4000-8000-000000000002")
                ? "•••• 1052" : Sms.MaskedContact;
            if (!staff && p.DeliveredAt == null && p.ResolvedAt == null)
                p.SmsClarification = await db.ExecuteScalarAsync<bool>("""
                    SELECT EXISTS(SELECT FROM sms_inbound WHERE workspace_id=@Workspace AND customer_id=@CustomerId
                      AND enrollment_id=@EnrollmentId AND status='pending')
                    """, new { p.Workspace, p.CustomerId, Sms.EnrollmentId });
            if (staff && p.SmsStatus == "pending" && Sms.Mode == "live")
                p.CanReleaseSms = await Releasable(p) != null;
        }
        p.Timeline = (await db.QueryAsync<Entry>(ActivityQuery + " ORDER BY t.sequence", new { p.Workspace, p.Id, staff })).ToList();
        if (staff) p.TaskDetail = Policy.DescribeTask(p);
        else
        {
            p.TaskId = p.EvidenceId = p.Confirmation = null;
            p.TaskKind = p.TaskStatus = p.ReviewReason = null;
            p.TaskExpiry = null; p.Failed = p.Stalled = false;
        }
        return p;
    }
    static QueueItem Item(Parcel p)
    {
        var due = p.Status is "scheduled" or "queued" ? p.DueAt : p.Eta;
        QueueItem Result(string state, string action, DateTime? deadline = null) => new(p.Reference, p.CustomerName, p.Owner, state, action, deadline);
        if (p.BookingStatus == "uncertain") return Result("failed", "Check the existing courier booking");
        if (p.SmsStatus == "uncertain") return Result("failed", "Check SMS status before contacting the customer");
        if (p.SmsStatus == "failed" && p.DeliveredAt == null) return Result("failed", "Review failed SMS");
        if (p.SmsStatus == "pending" && p.SmsChannel == "twilio") return Result("review", "Review queued SMS", due);
        if (p.DisputeOpen) return Result("review", "Review disputed delivery");
        if (p.ReviewReason == "conflict") return Result("review", "Check conflicting scans");
        if (p.DeliveredAt != null) return Result("resolved", p.DisputeResolvedAt != null ? "Delivery review closed" : "Delivered");
        if (p.TaskEscalatedAt != null) return Result("overdue", "Escalated depot call", p.TaskExpiry);
        if (p.TaskId != null) return Result(p.TaskExpiry <= p.ClockAt ? "overdue" : "review",
            p.TaskKind == "premium" ? "Review premium slot" : "Check entrance with depot", p.TaskExpiry);
        if (p.Failed || p.Stalled) return Result("failed", "Review failed work");
        if (p.BookingStatus is "pending" or "submitting") return Result("open", "Awaiting courier confirmation");
        if (p.ReviewReason == "access") return Result("review", p.EvidenceId == null ? "Check entrance with depot" : "Review redelivery options");
        if (p.FiredAt != null && p.Status is "scheduled" or "queued") return Result("overdue", "Delay text due", p.DueAt);
        if (p.Owner == "operator" && p.Status != "scheduled") return Result("paused", "Dispatch owns this case");
        if (p.Status == "sent") return Result("open", "Awaiting delivery");
        if (p.PendingMessages > 0 && p.Status != "scheduled") return Result("open", "Reply queued");
        if (p.SmsConsent && p.Status != "scheduled") return Result("open", "Choosing check time");
        return Result(due <= p.ClockAt ? "overdue" : due <= p.ClockAt.AddMinutes(30) ? "due_soon" : "open",
                      p.Status == "scheduled" ? "Check for delivery" : "Expected delivery", due);
    }
    async Task<QueueItem[]> Queue(Actor actor)
    {
        string[] priority = ["overdue", "review", "failed", "due_soon", "paused", "open", "resolved"];
        return (await db.QueryAsync<Parcel>(Query + " ORDER BY c.resolved_at DESC NULLS FIRST,c.id DESC", actor))
            .DistinctBy(x => x.Reference).Select(Item).OrderBy(x => Array.IndexOf(priority, x.State))
            .ThenBy(x => x.Deadline ?? DateTime.MaxValue).ThenBy(x => x.Reference).ToArray();
    }

    public static void Map(WebApplication app)
    {
        app.MapGet("/api/me/parcels/{reference}", async (string reference, Desk desk, HttpContext ctx) =>
            await desk.Read(ctx, reference, "customer"));
        app.MapGet("/api/dispatch/parcels/{reference}", async (string reference, Desk desk, HttpContext ctx) =>
            await desk.Read(ctx, reference, "operator"));
        app.MapGet("/api/dispatch/queue", async (Desk desk, HttpContext ctx, NpgsqlConnection conn) =>
            await desk.Queue(await Sessions.Identify(ctx, conn, "operator")));
        app.MapPost("/api/me/parcels/{reference}/messages", async (Desk d, HttpContext ctx, string reference, TextInput x) =>
            Results.Json(await d.Web(ctx, reference, "customer", new(x.RequestId, "customer.message", Body: x.Body)), statusCode: 202)).Produces<Receipt>(202);
        app.MapPost("/api/me/parcels/{reference}/commands", async (Desk d, HttpContext ctx, string reference, Input x) =>
            await d.Web(ctx, reference, "customer", x, "subscribe", "cancel", "sms_reply", "sms_stop", "sms_select"));
        app.MapPost("/api/demo/parcels/{reference}/commands", async (Desk d, HttpContext ctx, string reference, Input x) =>
            await d.Web(ctx, reference, "operator", x, "depot_failed", "depot_delivered", "partner_delivered", "advance", "deliver", "before_restart", "next_poll", "morning_review", "replay", "expire", "past_check"));
        app.MapPost("/api/dispatch/parcels/{reference}/notes", async (Desk d, HttpContext ctx, string reference, TextInput x) =>
            await d.Web(ctx, reference, "operator", new(x.RequestId, "operator.note", Body: x.Body)));
        app.MapPost("/api/v1/cases/{reference}/actions", async (Desk d, HttpContext ctx, string reference, Input x) =>
            Results.Json(await d.Act(ctx, reference, x), statusCode: x.Action == "book" ? 202 : 200)).Produces<Receipt>().Produces<Receipt>(202);
        Integration(app);
        app.MapPost("/hooks/courier", async (Desk d, HttpContext ctx) => await d.Webhook(ctx));
    }
    async Task<Parcel> Read(HttpContext ctx, string reference, string role) => await Snapshot(await Sessions.Identify(ctx, db, role), reference);
    async Task<Receipt> Web(HttpContext ctx, string reference, string role, Input x, params string[] allowed)
    {
        var actor = await Sessions.Identify(ctx, db, role);
        Require(allowed.Length == 0 || allowed.Contains(x.Action), "Action not allowed.", 403);
        return await Execute(actor, reference, x);
    }
    async Task<Receipt> Act(HttpContext ctx, string reference, Input x)
    {
        if (ctx.Request.Headers.ContainsKey("Authorization"))
        {
            Authenticate(ctx);
            Require(x.Action is "reply" or "schedule" or "send" or "review" or "assist" or "book" or "premium" or "failure", "Service action denied.", 403);
            return await Execute(Otto, reference, x);
        }
        return await Web(ctx, reference, "operator", x, "reply", "schedule", "cancel", "send", "release_sms", "takeover", "handback", "pause", "resume", "claim", "complete", "book", "premium", "approve", "reject", "assist", "late_finding", "reconcile", "feedback", "reopen_dispute", "resolve_dispute");
    }
}
