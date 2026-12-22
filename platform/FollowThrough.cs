using static Problem;

public static class DispatchPolicy
{
    public static bool ValidFeedback(Input x) =>
        x.DecisionSequence > 0 && x.Rating is "helpful" or "needs_review" && x.TraceId == null;

    public static bool CanChangeDispute(Parcel p, bool reopen) =>
        p.DeliveredAt != null && (reopen
            ? p.ResolvedAt != null && !p.DisputeOpen
            : p.ResolvedAt == null && p.DisputeOpen && p.Owner == "operator");

    // A dispute reopens the conversation only. Proof still fences other actions.
    public static bool AllowsAfterDelivery(Parcel p, string action) =>
        p.DisputeOpen && p.Owner == "operator" && action is "customer.message" or "reply";
}

public sealed partial class Desk
{
    // Use the same predicate to present rating controls and validate the POST.
    // A service receipt identifies a decision even when tracing is off.
    const string ActivityQuery = """
        SELECT t.sequence,t.occurred_at,t.source,t.body,CASE WHEN @staff THEN t.trace_id END AS trace_id,
          CASE WHEN @staff THEN t.audience END AS audience,
          CASE WHEN @staff THEN r.receipt_id IS NOT NULL AND f.rating IS NULL END AS can_rate,
          CASE WHEN @staff THEN f.rating END AS rating
        FROM timeline t
        LEFT JOIN web_requests r ON @staff AND r.workspace_id=t.workspace_id AND r.case_id=t.case_id
          AND r.receipt_id=t.receipt_id AND r.actor_id IS NULL AND t.source='Otto'
          AND r.action IN ('reply','schedule','send','review','assist','book','premium')
        LEFT JOIN decision_feedback f ON @staff AND f.workspace_id=t.workspace_id
          AND f.case_id=t.case_id AND f.decision_sequence=t.sequence
        WHERE t.workspace_id=@Workspace AND t.case_id=@Id AND (@staff OR t.audience='shared')
        """;

    async Task Feedback(Parcel p, Input x, Actor actor, Guid receipt)
    {
        Require(DispatchPolicy.ValidFeedback(x), "Select a decision and a valid rating.", 422);
        var decision = await db.QuerySingleOrDefaultAsync<Entry>(ActivityQuery + " AND t.sequence=@DecisionSequence",
            new { p.Workspace, p.Id, staff = true, x.DecisionSequence });
        Require(decision?.CanRate == true, "This decision cannot be rated.");
        await db.ExecuteAsync("""
            INSERT INTO decision_feedback(workspace_id,case_id,decision_sequence,rating,receipt_id)
            VALUES(@Workspace,@Id,@DecisionSequence,@Rating,@receipt)
            """, new { p.Workspace, p.Id, x.DecisionSequence, x.Rating, receipt });
        var label = x.Rating == "helpful" ? "Helpful" : "Needs review";
        var comment = string.IsNullOrWhiteSpace(x.Body) ? "" : " · " + x.Body.Trim();
        await Record(p, actor.Name, $"Otto decision #{x.DecisionSequence} · {label}{comment}", true, receipt);
        // Rating an old decision cannot invalidate current work. No version bump
        // or assignment change, and no comment in the metadata-only outbox.
        if (decision!.TraceId is Guid trace)
            await Event(p, "operator.feedback", actor, receipt, new { trace_id = trace, x.Rating });
    }

    async Task Dispute(Parcel p, bool reopen, Actor actor, Guid receipt, string reason)
    {
        Require(DispatchPolicy.CanChangeDispute(p, reopen), "Delivery review status has changed.");
        await Bump(p);
        // Delivery retired commitments and approvals. Never resurrect them or
        // permit an earlier automation assignment to acquire this case.
        await db.ExecuteAsync("""
            UPDATE cases SET dispute_open=@reopen,owner='operator',assignment=assignment+1,
              automation_failed=false,review_reason=NULL,
              resolved_at=CASE WHEN @reopen THEN NULL ELSE @ClockAt END,
              dispute_resolved_at=CASE WHEN @reopen THEN NULL ELSE @ClockAt END
            WHERE workspace_id=@Workspace AND id=@Id
            """, new { p.Workspace, p.Id, p.ClockAt, reopen });
        await Record(p, actor.Name, (reopen ? "Delivery disputed. " : "Dispute resolved. ") + reason.Trim(), true, receipt);
        await Record(p, "Dispatch", reopen
            ? "We’re reviewing the delivery record. You can send Dispatch a message here."
            : "Dispatch has closed the delivery review.", false, receipt);
    }

    // Called under the workspace lock on every demo clock change and by the
    // timer worker for overdue calls inherited from an earlier deployment.
    async Task EscalateCalls()
    {
        var overdue = await db.QueryAsync<Parcel>("""
            UPDATE tasks t SET escalated_at=w.clock_at FROM workspaces w
            WHERE t.workspace_id=@Workspace AND w.id=t.workspace_id AND t.kind='access'
              AND t.status IN ('open','claimed') AND t.escalated_at IS NULL AND t.expires_at<=w.clock_at
            RETURNING t.workspace_id AS workspace,t.case_id AS id,t.expires_at AS task_expiry
            """, new { Workspace });
        foreach (var p in overdue)
            await Record(p, "Dispatch", $"Escalated overdue depot call. Due at {Wire.Time(p.TaskExpiry!.Value)} London.", true);
    }
}
