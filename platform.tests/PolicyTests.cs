using Xunit;

public class PolicyTests
{
    static Parcel FailedAttempt() => new()
    {
        ScanStatus = "attempt_failed",
        ScanAt = new DateTime(2026, 7, 6, 17, 35, 0, DateTimeKind.Utc),
        EvidenceId = Guid.NewGuid(),
        Finding = "The blue gate opens at 09:00.",
        Assignment = 3
    };

    [Fact]
    public void AVerifiedFindingReplacesAssistanceWithAnEligibleStandardSlot()
    {
        var p = FailedAttempt();
        Assert.Equal(["standard-am"], Policy.DeliveryOptions(p, true));
        Assert.False(Policy.CanAssist(p));
        p.Finding = null;
        Assert.Empty(Policy.DeliveryOptions(p, true));
        p.EvidenceId = null;
        Assert.True(Policy.CanAssist(p));
        p.TaskId = Guid.NewGuid();
        Assert.False(Policy.CanAssist(p));
    }

    [Theory]
    [InlineData("pending")]
    [InlineData("submitting")]
    [InlineData("uncertain")]
    [InlineData("confirmed")]
    public void ExistingBookingBlocksBothNewTasksAndNewSlots(string status)
    {
        var p = FailedAttempt();
        p.BookingStatus = status;
        Assert.Empty(Policy.DeliveryOptions(p, false));
        Assert.Empty(Policy.DeliveryOptions(p, true));
        p.EvidenceId = null;
        Assert.False(Policy.CanAssist(p));
    }

    [Fact]
    public void PremiumDecisionCannotSilentlySwitchToStandardOnHandback()
    {
        var p = FailedAttempt();
        p.TaskKind = "premium";
        p.TaskStatus = "approved";
        p.TaskId = Guid.NewGuid();
        Assert.Empty(Policy.DeliveryOptions(p, false));
        Assert.Empty(Policy.DeliveryOptions(p, true));
        p.TaskId = null;
        p.PremiumDeclined = true;
        p.Assignment++;
        Assert.Empty(Policy.DeliveryOptions(p, true));
        Assert.False(Policy.CanAssist(p));
        Assert.Equal(["standard-am"], Policy.DeliveryOptions(p, false));
    }

    [Fact]
    public void ConfirmationMustStillMatchTheCurrentCase()
    {
        var p = FailedAttempt();
        var evidence = p.EvidenceId!.Value;
        Assert.True(Policy.ConfirmationApplies(p, evidence, 3));
        Assert.False(Policy.ConfirmationApplies(p, Guid.NewGuid(), 3));
        Assert.False(Policy.ConfirmationApplies(p, evidence, 2));
        p.TrackingUncertain = true;
        Assert.False(Policy.ConfirmationApplies(p, evidence, 3));
        Assert.Empty(Policy.DeliveryOptions(p, true));
        p.TrackingUncertain = false;
        p.DeliveredAt = p.ScanAt;
        Assert.False(Policy.ConfirmationApplies(p, evidence, 3));
        Assert.Empty(Policy.DeliveryOptions(p, false));
    }

    [Fact]
    public async Task OnlyFreshBookingsCanPostAndReconciliationUsesTheSameId()
    {
        const string partner = "http://partner:8080";
        var id = Guid.NewGuid();
        using var first = Courier.BookingOperation(partner, id, "standard-am", "pending");
        Assert.Equal(HttpMethod.Post, first.Method);
        Assert.Contains(id.ToString(), await first.Content!.ReadAsStringAsync());
        using var check = Courier.BookingOperation(partner, id, "standard-am", "submitting");
        Assert.Equal(HttpMethod.Get, check.Method);
        Assert.Equal($"/bookings/{id}", check.RequestUri!.AbsolutePath);
        Assert.Null(check.Content);
        Assert.Throws<InvalidOperationException>(() => Courier.BookingOperation(partner, id, "standard-am", "uncertain"));
    }

    [Fact]
    public void TaskDetailsAndFindingStayOutOfOrdinaryParcelSerialization()
    {
        var p = FailedAttempt();
        p.TaskKind = "access";
        Assert.Contains("18:35", Policy.DescribeTask(p)!.Evidence);
        p.TaskKind = "premium";
        var json = System.Text.Json.JsonSerializer.Serialize(p, Wire.Json);
        Assert.DoesNotContain("blue gate", json);
        Assert.DoesNotContain("task_detail", json);
        Assert.DoesNotContain("booking_id", json);
        Assert.DoesNotContain("superseded_task_id", json);
        p.TaskDetail = Policy.DescribeTask(p);
        Assert.Equal(p.Finding, p.TaskDetail!.Evidence);
        Assert.Contains("blue gate", System.Text.Json.JsonSerializer.Serialize(p, Wire.Json));
    }

    [Theory]
    [InlineData(0, true)]
    [InlineData(300, true)]
    [InlineData(301, false)]
    [InlineData(-301, false)]
    public void SignatureBindsExactBytesAndRealTime(int skew, bool valid)
    {
        var key = Guid.NewGuid().ToString();
        var body = "delivered"u8.ToArray();
        var hash = System.Security.Cryptography.HMACSHA256.HashData(System.Text.Encoding.UTF8.GetBytes(key), "1700000000.delivered"u8.ToArray());
        var mac = Convert.ToHexStringLower(hash);
        Assert.Equal(valid, Courier.Verified(key, "1700000000", mac, body, 1700000000 + skew));
        Assert.False(Courier.Verified(key, "1700000000", mac, [], 1700000000));
    }

    [Fact]
    public void ApprovalRequiresExactVersionWindowSlotAndReviewer()
    {
        var now = DateTime.UtcNow;
        var reviewer = Guid.NewGuid();
        bool Valid(int version, DateTime expiry, string slot, Guid? person) => Policy.ApprovalValid(4, version, now, expiry, slot, "am", person);
        Assert.True(Valid(4, now.AddMinutes(1), "am", reviewer));
        Assert.False(Valid(4, now, "am", reviewer));
        Assert.False(Valid(4, now.AddMinutes(1), "pm", reviewer));
        Assert.False(Valid(5, now.AddMinutes(1), "am", reviewer));
        Assert.False(Valid(4, now.AddMinutes(1), "am", null));
    }

    [Fact]
    public void DispatchRechecksOwnershipConsentEvidenceAndClock()
    {
        var p = new Parcel { ClockAt = DateTime.UtcNow, Status = "queued", SmsConsent = true, Fresh = true, GrantActive = true, CanDispatch = true, Owner = "service-a" };
        p.DueAt = p.ClockAt;
        bool Allowed() => Policy.Sendable(p, true, 0);
        Assert.True(Allowed());
        Assert.False(Policy.Sendable(p, true, 1));
        p.Owner = "operator"; Assert.False(Allowed());
        Assert.True(Policy.Sendable(p, false, 0));
        p.Owner = "service-a"; p.Fresh = false; Assert.False(Allowed());
        p.Fresh = true; p.SmsConsent = false; Assert.False(Allowed());
        p.SmsConsent = true; p.DeliveredAt = p.ClockAt; Assert.False(Allowed());
        p.DeliveredAt = null; p.DueAt = p.ClockAt.AddMinutes(1); Assert.False(Allowed());
    }
}
