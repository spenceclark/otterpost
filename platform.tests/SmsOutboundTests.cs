using System.Text.Json;
using Xunit;

public class SmsOutboundTests
{
    sealed class Gateway : ISmsGateway
    {
        public string Mode { get; set; } = "live";
        public Guid CustomerId { get; } = Guid.NewGuid();
        public string MaskedContact => "•••• 2345";
        public string EnrollmentId => "test-enrolment";
        public int DailySegments { get; set; } = 1;
        public Guid? ArmId { get; set; } = Guid.NewGuid();
        public Task<SmsSubmission> SubmitAsync(Guid notificationId, string body) =>
            throw new InvalidOperationException("No provider I/O in policy tests.");
    }

    [Fact]
    public void OnlyOneReviewedGsmSegmentCanBeCharged()
    {
        Assert.InRange(SmsPolicy.DelayText.Length, 1, 160);
        Assert.Matches("^[a-zA-Z0-9 .:?]+$", SmsPolicy.DelayText);
    }

    [Fact]
    public void ReceiptCannotReopenSubmittedWorkOrMoveBackwards()
    {
        Assert.Equal("queued", SmsPolicy.Advance("uncertain", "accepted"));
        Assert.Equal("sent", SmsPolicy.Advance("queued", "sent"));
        Assert.Equal("delivered", SmsPolicy.Advance("sent", "delivered"));
        Assert.Equal("delivered", SmsPolicy.Advance("uncertain", "delivered"));
        Assert.Equal("failed", SmsPolicy.Advance("sent", "undelivered"));
        Assert.Equal("failed", SmsPolicy.Advance("uncertain", "failed"));
        Assert.Equal("delivered", SmsPolicy.Advance("failed", "delivered"));
        Assert.Null(SmsPolicy.Advance("failed", "sent"));
        Assert.Null(SmsPolicy.Advance("sent", "sending"));
        Assert.Null(SmsPolicy.Advance("queued", "queued"));
        foreach (var current in new[] { "pending", "suppressed", "delivered" })
            foreach (var update in new[] { "queued", "sent", "delivered", "failed", "undelivered" })
                Assert.Null(SmsPolicy.Advance(current, update));
        Assert.Throws<Problem>(() => SmsPolicy.Advance("uncertain", "arbitrary"));
    }

    [Fact]
    public void ReleaseNeedsAnArmedFreshMatchingConsentAndCurrentAssignment()
    {
        var sms = new Gateway();
        var now = DateTime.UtcNow;
        var p = new Parcel
        {
            SmsStatus = "pending", SmsChannel = "twilio", SmsEnrollment = sms.EnrollmentId,
            CustomerId = sms.CustomerId, Status = "queued", SmsConsent = true, ScanStatus = "out_for_delivery",
            Assignment = 2, Owner = "service-a", Fresh = true, FiredAt = now, ClockAt = now,
            DueAt = now, GrantActive = true, CanDispatch = true
        };
        bool Allowed() => SmsPolicy.CanRelease(p, sms, true, 2);
        Assert.True(Allowed());
        Assert.False(SmsPolicy.CanRelease(p, sms, false, 1));
        sms.Mode = "disabled"; Assert.False(Allowed());
        sms.Mode = "simulated"; Assert.False(Allowed());
        sms.Mode = "live"; sms.DailySegments = 0; Assert.False(Allowed());
        sms.DailySegments = 1; sms.ArmId = null; Assert.False(Allowed());
        sms.ArmId = Guid.NewGuid(); p.SmsOptedOut = true; Assert.False(Allowed());
        p.SmsOptedOut = false; p.SmsConsent = false; Assert.False(Allowed());
        p.SmsConsent = true; p.SmsEnrollment = "previous-phone"; Assert.False(Allowed());
        p.SmsEnrollment = sms.EnrollmentId; p.CustomerId = Guid.NewGuid(); Assert.False(Allowed());
        p.CustomerId = sms.CustomerId; p.SmsChannel = "simulated"; Assert.False(Allowed());
        p.SmsChannel = "twilio"; p.ScanStatus = "attempt_failed"; Assert.False(Allowed());
        p.ScanStatus = "out_for_delivery"; p.Fresh = false; Assert.False(Allowed());
        p.Fresh = true; p.Owner = "operator"; Assert.False(Allowed());
        p.Owner = "service-a"; p.Status = "cancelled"; Assert.False(Allowed());
        p.Status = "queued"; Assert.True(Allowed());
        foreach (var state in new[] { "sent", "suppressed", "failed", "uncertain", "delivered", "queued" })
        {
            p.SmsStatus = state;
            Assert.False(Allowed());
        }
    }

    [Fact]
    public void EnrollmentAndUnprojectedContactAreNotSerialized()
    {
        var p = new Parcel { CustomerId = Guid.NewGuid(), SmsEnrollment = "private", SmsChannel = "twilio" };
        var json = JsonSerializer.SerializeToElement(p, Wire.Json);
        foreach (var name in new[] { "customer_id", "sms_channel", "sms_enrollment", "sms_contact" })
            Assert.False(json.TryGetProperty(name, out _));
    }
}
