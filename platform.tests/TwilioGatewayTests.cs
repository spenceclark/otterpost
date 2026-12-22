using System.Net;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Xunit;

// This handler never opens a socket. A real Twilio endpoint or credential
// must not be needed to exercise acceptance, refusal and a lost response.
public sealed class TwilioGatewayTests
{
    const string Account = "AC00000000000000000000000000000000";
    const string Sid = "SM00000000000000000000000000000000";
    const string Phone = "+447700900123";
    const string Origin = "https://demo.example.org";

    static IConfiguration Config(params (string Name, string Value)[] changes)
    {
        var c = new ConfigurationBuilder().AddInMemoryCollection().Build();
        c["APP_ENV"] = "filming";
        c["SMS_PROVIDER"] = "twilio";
        c["LIVE_SMS_ENABLED"] = "true";
        c["LIVE_SMS_ALLOWLIST"] = Phone;
        c["TWILIO_FROM_NUMBER"] = "+447700900456";
        c["TWILIO_CUSTOMER"] = "alex";
        c["TWILIO_PUBLIC_ORIGIN"] = Origin;
        c["TWILIO_ACCOUNT_SID"] = Account;
        c["TWILIO_AUTH_TOKEN"] = new string('0',32);
        c["LIVE_SMS_ARM_ID"] = Guid.NewGuid().ToString();
        c["SMS_DAILY_SEGMENT_LIMIT"] = "2";
        foreach (var change in changes) c[change.Name] = change.Value;
        return c;
    }

    [Theory]
    [InlineData("CI", "true")]
    [InlineData("OTTERPOST_REPLAY", "1")]
    [InlineData("OTTERPOST_E2E", "1")]
    [InlineData("APP_ENV", "local")]
    [InlineData("LIVE_SMS_ARM_ID", "")]
    [InlineData("TWILIO_ACCOUNT_SID", "invalid")]
    [InlineData("TWILIO_CUSTOMER", "operator")]
    [InlineData("TWILIO_PUBLIC_ORIGIN", "http://demo.example.org")]
    [InlineData("TWILIO_PUBLIC_ORIGIN", "https://demo.example.org/path")]
    [InlineData("LIVE_SMS_ALLOWLIST", "+447700900123,+447700900124")]
    [InlineData("SMS_DAILY_SEGMENT_LIMIT", "0")]
    [InlineData("SMS_PROVIDER", "simulated")]
    public void InvalidLiveCombinationsFailClosed(string key, string value) =>
        Assert.Throws<InvalidOperationException>(() => SmsChannels.Create(Config((key,value)), new Transport()));

    [Fact]
    public async Task DisabledTransportCannotSendAndChangedNumberInvalidatesConsent()
    {
        var transport = new Transport();
        var channel = SmsChannels.Create(Config(("LIVE_SMS_ENABLED","false")), transport);
        Assert.Equal("disabled", channel.Mode);
        Assert.Null(channel.ArmId);
        Assert.DoesNotContain(Phone, channel.MaskedContact);
        Assert.NotEqual(channel.EnrollmentId,
            SmsChannels.Create(Config(("LIVE_SMS_ALLOWLIST","+447700900124")), transport).EnrollmentId);
        Assert.Equal(channel.EnrollmentId, SmsChannels.Create(Config(), transport).EnrollmentId);
        await Assert.ThrowsAsync<InvalidOperationException>(() => channel.SubmitAsync(Guid.NewGuid(), "test"));
        Assert.Equal(0, transport.Calls);
    }

    [Theory]
    [InlineData(201,"queued")]
    [InlineData(400,"failed")]
    [InlineData(408,"uncertain")]
    [InlineData(503,"uncertain")]
    [InlineData(200,"uncertain")]
    [InlineData(0,"uncertain")]
    public async Task SubmissionBindsOneNotificationAndNeverRetries(int status, string expected)
    {
        var transport = new Transport(status);
        var channel = SmsChannels.Create(Config(), transport);
        var op = Guid.NewGuid();
        var result = await channel.SubmitAsync(op, "OtterPost: test");
        Assert.Equal(expected, result.Status);
        Assert.Equal(status == 201 ? Sid : null, result.Sid);
        Assert.Equal(1, transport.Calls);
        Assert.Equal(Origin + SmsChannels.Status + op, transport.Callback);
    }

    sealed class Transport(int status = 0) : HttpMessageHandler, IHttpClientFactory
    {
        public int Calls;
        public string Callback;
        public HttpClient CreateClient(string name)
        {
            Assert.Equal("twilio", name);
            return new HttpClient(this, false);
        }
        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken token)
        {
            Calls++;
            Assert.Equal(HttpMethod.Post, request.Method);
            Assert.Equal($"https://api.twilio.com/2010-04-01/Accounts/{Account}/Messages.json", request.RequestUri!.ToString());
            Assert.Equal("Basic", request.Headers.Authorization!.Scheme);
            var form = System.Web.HttpUtility.ParseQueryString(await request.Content!.ReadAsStringAsync(token));
            Assert.Equal(Phone, form["To"]);
            Assert.Equal("+447700900456", form["From"]);
            Assert.Equal("OtterPost: test", form["Body"]);
            Callback = form["StatusCallback"];
            if (status == 0) throw new TaskCanceledException();
            return new HttpResponseMessage((HttpStatusCode)status)
            {
                Content = new StringContent(status == 201
                    ? JsonSerializer.Serialize(new { sid = Sid, status = "queued", price = "0" })
                    : "unreadable response")
            };
        }
    }
}
