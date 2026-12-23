using System.Net;
using System.Net.Http.Headers;
using System.Text.RegularExpressions;
using Twilio.Security;
using static Problem;

public static class SmsChannels
{
    public const string Inbound = "/hooks/twilio/inbound";
    public const string Status = "/hooks/twilio/status/";

    public static ISmsGateway Create(IConfiguration config, IHttpClientFactory clients)
    {
        var provider = config["SMS_PROVIDER"] ?? "simulated";
        var enabled = config["LIVE_SMS_ENABLED"] ?? "false";
        if (provider == "simulated" && enabled == "false") return new SimulatedMailbox();
        if (provider != "twilio" || enabled is not ("true" or "false"))
            throw new InvalidOperationException("Invalid SMS provider or live-send setting.");
        return new TwilioGateway(config, clients, enabled == "true");
    }

    public static void Map(WebApplication app)
    {
        app.MapPost(Inbound, async (HttpContext ctx, Desk desk) =>
        {
            var gateway = RequireTwilio(desk);
            var form = await gateway.Verify(ctx.Request, Inbound);
            // Acknowledge unknown senders identically, without storing their text
            // or revealing whether a parcel or subscriber exists.
            if (gateway.Enrolled(form["From"]))
            {
                var body = form.GetValueOrDefault("OptOutType") == "STOP" ? "STOP" : form.GetValueOrDefault("Body");
                if (!string.IsNullOrWhiteSpace(body) && body.Length <= 1600)
                    await desk.ReceiveSms(form["MessageSid"], body);
            }
            return Results.Text("<Response/>", "application/xml");
        }).Accepts<Dictionary<string, string>>("application/x-www-form-urlencoded")
          .Produces<string>(StatusCodes.Status200OK, "application/xml");
        app.MapPost(Status + "{notificationId:guid}", async (Guid notificationId, HttpContext ctx, Desk desk) =>
        {
            var gateway = RequireTwilio(desk);
            var form = await gateway.Verify(ctx.Request, Status + notificationId.ToString("D"));
            await desk.SmsCallback(notificationId, form["MessageSid"], form.GetValueOrDefault("MessageStatus") ?? "");
            return Results.NoContent();
        }).Accepts<Dictionary<string, string>>("application/x-www-form-urlencoded")
          .Produces(StatusCodes.Status204NoContent);
    }

    static TwilioGateway RequireTwilio(Desk desk) =>
        desk.Sms as TwilioGateway ?? throw new Problem(404, "SMS hooks are disabled.");
}

// One deployment binds a two-way Twilio number to one opted-in demo customer.
// The gateway owns all transport credentials. No recipient comes from an action.
public sealed class TwilioGateway : ISmsGateway
{
    readonly IHttpClientFactory clients;
    readonly string account, secret, from, recipient, origin;
    public Guid CustomerId { get; }
    public string MaskedContact => "•••• " + recipient[^4..];
    public string EnrollmentId { get; }
    public string Mode { get; }
    public int DailySegments { get; }
    public Guid? ArmId { get; }

    internal TwilioGateway(IConfiguration config, IHttpClientFactory clients, bool live)
    {
        this.clients = clients;
        string Required(string key, string pattern)
        {
            var value = config[key];
            if (value == null || !Regex.IsMatch(value, pattern))
                throw new InvalidOperationException($"Missing or invalid {key}.");
            return value;
        }
        account = Required("TWILIO_ACCOUNT_SID", @"\AAC[0-9a-fA-F]{32}\z");
        secret = Required("TWILIO_AUTH_TOKEN", @"\A[0-9a-fA-F]{32}\z");
        from = Required("TWILIO_FROM_NUMBER", @"\A\+44[1-9][0-9]{9}\z");
        recipient = Required("LIVE_SMS_ALLOWLIST", @"\A\+[1-9][0-9]{7,14}\z");
        if (from == recipient) throw new InvalidOperationException("SMS endpoints must be distinct.");
        CustomerId = config["TWILIO_CUSTOMER"] switch
        {
            "alex" => Guid.Parse("20000000-0000-4000-8000-000000000001"),
            "sam" => Guid.Parse("20000000-0000-4000-8000-000000000002"),
            _ => throw new InvalidOperationException("Choose an enrolled demo customer.")
        };
        if (!Uri.TryCreate(config["TWILIO_PUBLIC_ORIGIN"], UriKind.Absolute, out var url) ||
            url.Scheme != Uri.UriSchemeHttps || url.UserInfo.Length != 0 || url.IsLoopback ||
            url.AbsolutePath != "/" || url.Query.Length != 0 || url.Fragment.Length != 0)
            throw new InvalidOperationException("Configure a public HTTPS origin for SMS hooks.");
        origin = url.GetLeftPart(UriPartial.Authority);
        EnrollmentId = Convert.ToHexString(HMACSHA256.HashData(Encoding.UTF8.GetBytes(secret),
            Encoding.UTF8.GetBytes($"{account}|{from}|{recipient}|{CustomerId:D}")));

        Mode = live ? "live" : "disabled";
        if (!live) return;
        // A deployment authorisation is consumed durably by the outbox. A
        // restart, repeated release or simulator reset cannot replenish it.
        if (config["APP_ENV"] != "filming" ||
            new[] { "CI", "GITHUB_ACTIONS", "OTTERPOST_REPLAY", "OTTERPOST_E2E" }
                .Any(k => config[k] is not (null or "" or "0" or "false")) ||
            !Guid.TryParseExact(config["LIVE_SMS_ARM_ID"], "D", out var arm) || arm == Guid.Empty ||
            !int.TryParse(config["SMS_DAILY_SEGMENT_LIMIT"], out var limit) || limit is < 1 or > 10)
            throw new InvalidOperationException("Live SMS requires an isolated filming deployment, one arm ID and a 1–10 segment budget.");
        DailySegments = limit;
        ArmId = arm;
    }

    public bool Enrolled(string sender) => Wire.Equal(sender, recipient);

    public async Task<Dictionary<string, string>> Verify(HttpRequest request, string path)
    {
        // Always validate the configured URL. Never derive it from Host or
        // forwarded headers. Our registered hook URLs have no query string.
        Require(request.Path == path && !request.QueryString.HasValue &&
            request.ContentType?.Split(';')[0].Trim().Equals("application/x-www-form-urlencoded",
                StringComparison.OrdinalIgnoreCase) == true, "Invalid SMS request.", 400);
        Require(request.Headers["X-Twilio-Signature"].Count == 1, "Invalid SMS signature.", 403);
        var signature = request.Headers["X-Twilio-Signature"].ToString();
        var fields = new Dictionary<string, string>(StringComparer.Ordinal);
        try
        {
            // Preserve all original fields including new provider parameters.
            // Reject repeated keys instead of joining them ambiguously.
            foreach (var (key, values) in await request.ReadFormAsync())
            {
                Require(values.Count == 1, "Invalid SMS form.", 400);
                fields.Add(key, values.ToString());
            }
        }
        catch (InvalidDataException) { throw new Problem(400, "Invalid SMS form."); }
        Require(new RequestValidator(secret).Validate(origin + path, fields, signature), "Invalid SMS signature.", 403);
        Require(fields.GetValueOrDefault("AccountSid") == account &&
            (path == SmsChannels.Inbound
              ? fields.GetValueOrDefault("To") == from && fields.ContainsKey("From")
              : fields.GetValueOrDefault("From") == from && fields.GetValueOrDefault("To") == recipient),
            "Invalid SMS endpoint.", 403);
        Require(IsSid(fields.GetValueOrDefault("MessageSid")), "Invalid SMS identifier.", 422);
        return fields;
    }

    static bool IsSid(string? sid) => sid != null && Regex.IsMatch(sid, @"\ASM[0-9a-fA-F]{32}\z");

    public async Task<SmsSubmission> SubmitAsync(Guid notificationId, string body)
    {
        if (Mode != "live" || ArmId == null || notificationId == Guid.Empty)
            throw new InvalidOperationException("Live SMS is disabled.");
        using var client = clients.CreateClient("twilio");
        using var request = new HttpRequestMessage(HttpMethod.Post,
            $"https://api.twilio.com/2010-04-01/Accounts/{account}/Messages.json");
        request.Headers.Authorization = new AuthenticationHeaderValue("Basic",
            Convert.ToBase64String(Encoding.ASCII.GetBytes($"{account}:{secret}")));
        request.Content = new FormUrlEncodedContent(new Dictionary<string, string>
        {
            ["From"] = from,
            ["To"] = recipient,
            ["Body"] = body,
            ["StatusCallback"] = origin + SmsChannels.Status + notificationId.ToString("D")
        });
        // The caller has committed its one-shot reservation. Never automatically
        // repeat a POST with an unknown result or expose a provider error body.
        try
        {
            using var response = await client.SendAsync(request);
            if (!response.IsSuccessStatusCode)
                return new((int)response.StatusCode is >= 400 and < 500 &&
                    response.StatusCode != HttpStatusCode.RequestTimeout ? "failed" : "uncertain");
            var result = await response.Content.ReadFromJsonAsync<MessageResult>(Wire.Json);
            if (result == null || !IsSid(result.Sid)) return new("uncertain");
            return new(result.Status switch
            {
                "queued" or "accepted" or "sending" => "queued",
                "sent" or "delivered" => result.Status,
                "failed" or "undelivered" or "canceled" => "failed",
                _ => "uncertain"
            }, result.Sid);
        }
        catch (Exception ex) when (ex is HttpRequestException or OperationCanceledException or JsonException or IOException)
        {
            return new("uncertain");
        }
    }

    [JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Skip)]
    sealed record MessageResult(string? Sid, string? Status);
}
