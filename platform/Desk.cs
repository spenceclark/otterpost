using static Problem;

public record Input(Guid RequestId, string? Action = null, long? ExpectedVersion = null, string? Body = null,
    DateTime? DueAt = null, Guid? EvidenceId = null, string? Slot = null, Guid? ApprovalId = null,
    long? Generation = null, Guid? Principal = null, long? Assignment = null,
    string? Visibility = null, string? Scope = null, Guid? Subject = null, bool Verified = false,
    DateTime? ExpiresAt = null, Guid? Supersedes = null);
public record Receipt(Guid RequestId, Guid ReceiptId, long Version, string Status, Guid? CommitmentId = null, long? Generation = null, DateTime? DueAt = null, long? Assignment = null);
public record TaskDetail(string Question, string Evidence, string Checks, string NextAction);
public class Entry
{
    public long Sequence { get; set; }
    public DateTime OccurredAt { get; set; }
    public string Source { get; set; } = "";
    public string Body { get; set; } = "";
    public Guid? ReceiptId { get; set; }
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)] public string? Audience { get; set; }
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
    [JsonIgnore] public Guid? ConsentId { get; set; }
    [JsonIgnore] public Guid? PromiseOperation { get; set; }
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
    [JsonIgnore] public bool CanDispatch { get; set; }
    [JsonIgnore] public bool GrantActive { get; set; }
    [JsonIgnore] public Guid? CommitmentId { get; set; }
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
public sealed partial class Desk(NpgsqlConnection db, IConfiguration config, IHttpClientFactory clients)
{
    public static readonly Guid Workspace = Guid.Parse("10000000-0000-4000-8000-000000000001");
    const string Query = """
        SELECT c.workspace_id AS workspace,c.id,c.shipment_id AS shipment,c.control_version,c.owner,c.assignment,
          c.consent_id,c.sms_consent,c.review_reason,c.dispute_open,c.dispute_resolved_at,c.resolved_at,
          w.clock_at,EXISTS(SELECT FROM accounts g WHERE g.workspace_id=c.workspace_id AND g.id::text=c.owner
            AND g.role='service' AND NOT g.suspended AND 'send'=ANY(g.permissions)) AS can_dispatch,
          EXISTS(SELECT FROM accounts g WHERE g.workspace_id=c.workspace_id AND g.id::text=c.owner AND g.role='service' AND NOT g.suspended) AS grant_active,s.reference,s.eta,s.scan_at,
          s.customer_id,c.sms_enrollment,o.status AS sms_status,o.channel AS sms_channel,
          EXISTS(SELECT FROM sms_optouts so WHERE so.workspace_id=c.workspace_id AND so.customer_id=s.customer_id) AS sms_opted_out,
          s.scan_status,s.delivered_at,a.display_name AS customer_name,f.status,f.due_at,f.fired_at,
          coalesce(f.generation,0) AS generation,f.operation_id AS promise_operation,f.id AS commitment_id,
          coalesce(c.review_reason='conflict' AND s.delivered_at IS NULL,false) AS tracking_uncertain,
          t.failures>=3 AS failed,t.next_poll_at>w.clock_at AND t.failures=0 AS fresh,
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
        if (actor.Role == "service")
            Require(actor.Permissions!.Contains("read") && p.Owner == actor.Id.ToString() && p.GrantActive && p.ResolvedAt == null && p.DeliveredAt == null, "Case not found.", 404);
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
        if (p.SmsEnrolled && actor.Role != "service")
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
        else if (actor.Role == "service") p.CustomerName = "Customer";
        else
        {
            p.TaskId = p.EvidenceId = p.Confirmation = null;
            p.TaskKind = p.TaskStatus = p.ReviewReason = null;
            p.TaskExpiry = null; p.Failed = false;
        }
        return p;
    }
    public static void Map(WebApplication app)
    {
        Integration(app);
        app.MapPost("/hooks/courier", async (Desk d, HttpContext ctx) => await d.Webhook(ctx));
    }
}
