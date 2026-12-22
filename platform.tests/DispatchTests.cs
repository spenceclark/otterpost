using System.Text.Json;
using Xunit;

public class DispatchTests
{
    [Fact]
    public void FeedbackRequiresALocalDecisionAndNeverAcceptsATraceOverride()
    {
        var input = new Input(Guid.NewGuid(), "feedback", DecisionSequence: 4, Rating: "helpful");
        Assert.True(DispatchPolicy.ValidFeedback(input));
        Assert.True(DispatchPolicy.ValidFeedback(input with { Rating = "needs_review" }));
        Assert.False(DispatchPolicy.ValidFeedback(input with { TraceId = Guid.NewGuid() }));
        Assert.False(DispatchPolicy.ValidFeedback(input with { Rating = "free-form comment" }));
        Assert.False(DispatchPolicy.ValidFeedback(input with { DecisionSequence = 0 }));
        Assert.False(DispatchPolicy.ValidFeedback(input with { DecisionSequence = null }));
    }

    [Fact]
    public void AddedFeedbackFieldsLeaveOldReceiptHashesStable()
    {
        var request = new Input(Guid.NewGuid(), "reply", 3, "I’m checking.");
        var oldPayload = JsonSerializer.Serialize(new
        {
            request.RequestId, request.Action, request.ExpectedVersion, request.Body,
            request.DueAt, request.EvidenceId, request.Slot, request.ApprovalId,
            request.TraceId, request.Events, request.Generation, request.InterruptId
        }, Wire.Json);
        Assert.Equal(oldPayload, JsonSerializer.Serialize(request, Wire.Json));
    }

    [Fact]
    public void DisputeRequiresResolvedDeliveryProofAndStaffOwnershipToClose()
    {
        var p = new Parcel { Owner = "otto", ResolvedAt = DateTime.UtcNow };
        Assert.False(DispatchPolicy.CanChangeDispute(p, true));
        p.DeliveredAt = p.ResolvedAt;
        Assert.True(DispatchPolicy.CanChangeDispute(p, true));
        Assert.False(DispatchPolicy.CanChangeDispute(p, false));
        p.ResolvedAt = null;
        p.DisputeOpen = true;
        Assert.False(DispatchPolicy.CanChangeDispute(p, true));
        Assert.False(DispatchPolicy.CanChangeDispute(p, false));
        p.Owner = "operator";
        Assert.True(DispatchPolicy.CanChangeDispute(p, false));
    }

    [Fact]
    public void DisputingProofReopensConversationOnly()
    {
        var p = new Parcel { DeliveredAt = DateTime.UtcNow, Owner = "operator", DisputeOpen = true };
        Assert.True(DispatchPolicy.AllowsAfterDelivery(p, "reply"));
        Assert.True(DispatchPolicy.AllowsAfterDelivery(p, "customer.message"));
        foreach (var action in new[] { "book", "assist", "premium", "handback", "takeover", "sms_reply", "subscribe" })
            Assert.False(DispatchPolicy.AllowsAfterDelivery(p, action));
        p.DisputeOpen = false;
        Assert.False(DispatchPolicy.AllowsAfterDelivery(p, "reply"));
        Assert.False(DispatchPolicy.AllowsAfterDelivery(p, "customer.message"));
    }

    [Fact]
    public void PublicWireFormatExcludesStaffOnlyDecisionAndTaskFields()
    {
        var p = new Parcel { Timeline = [new Entry { Sequence = 2 }], DisputeOpen = true };
        var snapshot = JsonSerializer.SerializeToElement(p, Wire.Json);
        Assert.True(snapshot.GetProperty("dispute_open").GetBoolean());
        Assert.False(snapshot.TryGetProperty("task_escalated_at", out _));
        var entry = snapshot.GetProperty("timeline")[0];
        Assert.False(entry.TryGetProperty("rating", out _));
        Assert.False(entry.TryGetProperty("can_rate", out _));
    }
}
