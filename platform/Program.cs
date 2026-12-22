global using Dapper;
global using Npgsql;
global using System.Text.Json;
global using System.Text.Json.Serialization;
global using System.Security.Cryptography;
global using System.Text;
global using System.Diagnostics;
using Microsoft.AspNetCore.Http.Json;
using Microsoft.EntityFrameworkCore;
using OpenTelemetry.Trace;
using System.Threading.RateLimiting;

if (args is ["probe", var probe])
{
    using var http = new HttpClient();
    return (await http.GetAsync("http://localhost:8080/health/" + probe)).IsSuccessStatusCode ? 0 : 1;
}
var builder = WebApplication.CreateBuilder(args);
var services = builder.Services;
var config = builder.Configuration;
var partner = config["ROLE"] == "partner";
if (config["APP_ENV"] is not ("local" or "filming"))
    throw new InvalidOperationException("Use the local demo or an isolated filming environment.");
var dsn = config["OPERATIONS_DSN"] ?? throw new InvalidOperationException("Missing operational connection");
services.AddDbContext<Accounts>(o => o.UseNpgsql(dsn));
services.AddScoped(_ => new NpgsqlConnection(dsn));
services.AddSingleton<ISmsGateway>(s => SmsChannels.Create(config, s.GetRequiredService<IHttpClientFactory>()));
services.AddScoped(s => new Desk(s.GetRequiredService<NpgsqlConnection>(), config,
    s.GetRequiredService<IHttpClientFactory>()) { Sms = s.GetRequiredService<ISmsGateway>() });
services.AddHttpClient("twilio", c => c.Timeout = TimeSpan.FromSeconds(8))
    .RemoveAllLoggers()
    .ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler { AllowAutoRedirect = false, UseCookies = false });
services.AddHttpClient("internal", c => c.Timeout = TimeSpan.FromSeconds(3))
    .ConfigurePrimaryHttpMessageHandler(() => new HttpClientHandler { AllowAutoRedirect = false, UseProxy = false });
services.AddOpenTelemetry().WithTracing(b => b.AddAspNetCoreInstrumentation().AddHttpClientInstrumentation().AddSource("OtterPost"));
services.AddOpenApi();
services.Configure<Microsoft.AspNetCore.Routing.RouteHandlerOptions>(o => o.ThrowOnBadRequest = true);
services.Configure<JsonOptions>(o => Wire.Configure(o.SerializerOptions));
services.AddRateLimiter(o =>
{
    o.RejectionStatusCode = 429;
    o.GlobalLimiter = PartitionedRateLimiter.Create<HttpContext, string>(ctx =>
    {
        var bucket = ctx.Request.Path == "/api/session/login" ? "login" : ctx.Request.Method;
        return RateLimitPartition.GetFixedWindowLimiter($"{ctx.Connection.RemoteIpAddress}/{bucket}",
            _ => new FixedWindowRateLimiterOptions
            {
                PermitLimit = bucket switch { "login" => 20, "POST" => 60, _ => 400 },
                Window = TimeSpan.FromMinutes(1)
            });
    });
});
if (!partner) services.AddHostedService<Jobs>();
var app = builder.Build();
DefaultTypeMap.MatchNamesWithUnderscores = true;
app.Use(async (ctx, next) =>
{
    ctx.Response.Headers.CacheControl = "no-store";
    try { await next(); }
    catch (Problem e) when (!ctx.Response.HasStarted)
    {
        ctx.Response.StatusCode = e.Status;
        await ctx.Response.WriteAsJsonAsync(new { detail = e.Message });
    }
    catch (BadHttpRequestException) when (!ctx.Response.HasStarted)
    {
        ctx.Response.StatusCode = 422;
        await ctx.Response.WriteAsJsonAsync(new { detail = "Invalid input." });
    }
});
app.MapGet("/health/live", () => new { live = true });
if (partner) Courier.Map(app);
else
{
    // Validate channel settings before starting the outbox workers.
    _ = app.Services.GetRequiredService<ISmsGateway>();
    app.UseRateLimiter();
    app.MapGet("/health/ready", async (NpgsqlConnection db) => await db.ExecuteScalarAsync<int>("select max(version) from migrations") == 11 && Jobs.Healthy
        ? Results.Ok(new { ready = true }) : Results.StatusCode(503));
    app.MapOpenApi("/openapi.json");
    app.UseStaticFiles();
    foreach (var path in new[] { "/", "/dispatch" })
        app.MapGet(path, () => Results.File(Path.Combine(app.Environment.ContentRootPath, "wwwroot", "index.html"), "text/html"));
    Sessions.Map(app);
    Desk.Map(app);
    SmsChannels.Map(app);
}
app.Run();
return 0;

public class Problem(int status, string message) : Exception(message)
{
    public int Status => status;
    public static void Require(bool condition, string detail = "This case has changed.", int status = 409)
    { if (!condition) throw new Problem(status, detail); }
}

public static class Wire
{
    public static void Configure(JsonSerializerOptions options)
    {
        options.PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower;
        options.UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow;
        options.PropertyNameCaseInsensitive = false;
    }
    public static readonly JsonSerializerOptions Json = Create();
    static JsonSerializerOptions Create() { var o = new JsonSerializerOptions(); Configure(o); return o; }
    public static readonly TimeZoneInfo London = TimeZoneInfo.FindSystemTimeZoneById("Europe/London");
    public static string Time(DateTime utc) => TimeZoneInfo.ConvertTimeFromUtc(utc, London).ToString("HH:mm");
    public static string Key(string purpose) => File.ReadAllText("/keys/" + purpose).Trim();
    public static bool Equal(string a, string b) => CryptographicOperations.FixedTimeEquals(Encoding.UTF8.GetBytes(a), Encoding.UTF8.GetBytes(b));
    public static byte[] Hash(string s) => SHA256.HashData(Encoding.UTF8.GetBytes(s));
}
