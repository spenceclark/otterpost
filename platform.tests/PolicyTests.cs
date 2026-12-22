using Xunit;

public class PolicyTests
{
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
        var p = new Parcel { ClockAt = DateTime.UtcNow, Status = "queued", SmsConsent = true, Fresh = true, AutomationEnabled = true, Owner = "otto" };
        p.DueAt = p.ClockAt;
        bool Allowed() => Policy.Sendable(p, true, 0);
        Assert.True(Allowed());
        Assert.False(Policy.Sendable(p, true, 1));
        p.Owner = "operator"; Assert.False(Allowed());
        Assert.True(Policy.Sendable(p, false, 0));
        p.Owner = "otto"; p.Fresh = false; Assert.False(Allowed());
        p.Fresh = true; p.SmsConsent = false; Assert.False(Allowed());
        p.SmsConsent = true; p.DeliveredAt = p.ClockAt; Assert.False(Allowed());
        p.DeliveredAt = null; p.DueAt = p.ClockAt.AddMinutes(1); Assert.False(Allowed());
    }
}
