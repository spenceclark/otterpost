using Xunit;

public class MaintenanceTests
{
    [Theory]
    [InlineData(true)]
    [InlineData(false)]
    public void CancellationUsesAuthenticatedActor(bool scheduled)
    {
        Assert.StartsWith("You", Policy.Cancellation("customer", scheduled));
        Assert.StartsWith("Dispatch", Policy.Cancellation("operator", scheduled));
        Assert.DoesNotContain("You", Policy.Cancellation("service", scheduled));
    }

    [Fact]
    public void DeliveredSmsRequiresAStaffDispute()
    {
        var p = new Parcel { Owner = "operator", DeliveredAt = DateTime.UtcNow };
        Assert.False(Policy.ChatOpen(p));
        p.DisputeOpen = true;
        Assert.True(Policy.ChatOpen(p));
        p.Owner = "other";
        Assert.False(Policy.ChatOpen(p));
    }
}
