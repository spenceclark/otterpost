using System.Net;
using System.Text;
using Microsoft.Extensions.Configuration;
using Xunit;

public sealed class CarrierTests
{
    const string Account = "AC00000000000000000000000000000000";
    const string Key = "SK11111111111111111111111111111111";
    const string Password = "22222222222222222222222222222222";

    static IConfiguration Settings() => new ConfigurationBuilder().AddInMemoryCollection(
        new Dictionary<string,string>
        {
            ["TWILIO_REGION"]="ie1", ["TWILIO_ACCOUNT_SID"]=Account,
            ["TWILIO_AUTH_TOKEN"]=new string('0',32), ["TWILIO_API_KEY_SID"]=Key,
            ["TWILIO_API_KEY_SECRET"]=Password, ["TWILIO_FROM_NUMBER"]="+447700900456",
            ["LIVE_SMS_ALLOWLIST"]="+447700900123", ["TWILIO_CUSTOMER"]="alex",
            ["TWILIO_PUBLIC_ORIGIN"]="https://demo.example.org", ["SMS_PROVIDER"]="twilio",
            ["LIVE_SMS_ENABLED"]="true", ["LIVE_SMS_ARM_ID"]=Guid.NewGuid().ToString(),
            ["SMS_DAILY_SEGMENT_LIMIT"]="1", ["APP_ENV"]="filming"
        }).Build();

    [Theory]
    [InlineData("TWILIO_API_KEY_SID",Account)]
    [InlineData("TWILIO_API_KEY_SECRET","")]
    [InlineData("TWILIO_REGION","us1")]
    [InlineData("TWILIO_REGION","bogus")]
    [InlineData("TWILIO_AUTH_TOKEN","")]
    public void NoCredentialFallback(string field, string value)
    {
        var config = Settings();
        config[field] = value;
        Assert.Throws<InvalidOperationException>(() => SmsChannels.Create(config,new Handler()));
    }

    [Fact]
    public async Task MessagesUseOnlyRegionalKey()
    {
        var handler = new Handler();
        var config = Settings();
        var sms = SmsChannels.Create(config,handler);
        Assert.Equal("queued",(await sms.SubmitAsync(Guid.NewGuid(),SmsPolicy.DelayText)).Status);
        Assert.Equal(1,handler.Count);
        config["TWILIO_API_KEY_SECRET"] = new string('3',32);
        Assert.Equal(sms.EnrollmentId,SmsChannels.Create(config,handler).EnrollmentId);
        config["TWILIO_AUTH_TOKEN"] = new string('4',32);
        Assert.NotEqual(sms.EnrollmentId,SmsChannels.Create(config,handler).EnrollmentId);
    }

    sealed class Handler : HttpMessageHandler, IHttpClientFactory
    {
        public int Count;
        public HttpClient CreateClient(string name) => new(this,false);
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request,CancellationToken token)
        {
            Count++;
            Assert.Equal(HttpMethod.Post,request.Method);
            Assert.Equal($"https://api.dublin.ie1.twilio.com/2010-04-01/Accounts/{Account}/Messages.json",request.RequestUri!.ToString());
            Assert.Equal("Basic " + Convert.ToBase64String(Encoding.ASCII.GetBytes(Key+":"+Password)),request.Headers.Authorization!.ToString());
            return Task.FromResult(new HttpResponseMessage(HttpStatusCode.Created)
            {
                Content = new StringContent("""{"status":"queued","sid":"SM00000000000000000000000000000000"}""")
            });
        }
    }

    [Fact]
    public void ClockNeverOvershootsOrReusesElapsedTimeOnReschedule()
    {
        var clock = new FilmingClock();
        var start = DateTime.UtcNow;
        var due = start.AddMinutes(12);
        var id = Guid.NewGuid();
        Assert.Equal(start,clock.Target(id,1,start,due,TimeSpan.Zero));
        Assert.Equal(start.AddMinutes(5),clock.Target(id,1,start,due,TimeSpan.FromSeconds(1)));
        Assert.Equal(due,clock.Target(id,1,start,due,TimeSpan.FromSeconds(3)));
        Assert.Equal(due,clock.Target(id,2,due,due.AddHours(1),TimeSpan.FromSeconds(60)));
        Assert.Equal(due,clock.Target(id,2,due,start,TimeSpan.FromSeconds(70)));
    }
}
