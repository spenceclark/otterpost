using Xunit;

public class SmsInboundTests
{
    [Theory]
    [InlineData("STOP")]
    [InlineData(" stopAll ")]
    [InlineData("cancel")]
    [InlineData("unsubscribe")]
    [InlineData("END")]
    [InlineData("Quit")]
    [InlineData("REVOKE")]
    [InlineData("OPT OUT")]
    public void OptOutDoesNotDependOnACurrentAssignment(string text)
    {
        Assert.Equal("stopped", InboundPolicy.Route(text, false, 0));
        Assert.Equal("stopped", InboundPolicy.Route(text, false, 2));
        Assert.Equal("stopped", InboundPolicy.Route(text, true, 1));
    }

    [Fact]
    public void OnlyOneActiveCaseCanAutoRouteAnEnrolledSender()
    {
        Assert.Equal("ignored", InboundPolicy.Route("The blue gate", false, 0));
        Assert.Equal("routed", InboundPolicy.Route("Stop at the side entrance", false, 1));
        Assert.Equal("pending", InboundPolicy.Route("OP-1047 please", false, 2));
        Assert.Equal("pending", InboundPolicy.Route("The blue gate", false, 3));
        Assert.Equal("ignored", InboundPolicy.Route("  ", false, 1));
        Assert.Equal("ignored", InboundPolicy.Route("START", true, 1));
    }
}
