using static Problem;

public static class DispatchPolicy
{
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
    const string ActivityQuery = """
        SELECT t.sequence,t.occurred_at,t.source,t.body,CASE WHEN @staff THEN t.receipt_id END AS receipt_id,
          CASE WHEN @staff THEN t.audience END AS audience
        FROM timeline t WHERE t.workspace_id=@Workspace AND t.case_id=@Id AND (@staff OR t.audience='shared')
        """;

    async Task Dispute(Parcel p, bool reopen, Actor actor, Guid receipt, string reason)
    {
        Require(DispatchPolicy.CanChangeDispute(p, reopen), "Delivery review status has changed.");
        await Bump(p);
        // Delivery retired commitments and approvals. Never resurrect them or
        // permit an earlier automation assignment to acquire this case.
        await db.ExecuteAsync("""
            UPDATE cases SET dispute_open=@reopen,owner='operator',assignment=assignment+1,
              review_reason=NULL,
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
