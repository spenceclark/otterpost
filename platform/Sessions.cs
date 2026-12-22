using Microsoft.EntityFrameworkCore;
using System.Runtime.InteropServices;
using static Problem;

public sealed class Account
{
    public Guid workspace_id { get; set; }
    public Guid id { get; set; }
    public required string username { get; set; }
    public required string display_name { get; set; }
    public required string password_hash { get; set; }
    public required string role { get; set; }
}

public sealed class Accounts(DbContextOptions<Accounts> options) : DbContext(options)
{
    public DbSet<Account> Users => Set<Account>();
    protected override void OnModelCreating(ModelBuilder model)
    {
        model.Entity<Account>().ToTable("accounts", "otterpost").HasKey(a => new { a.workspace_id, a.id });
    }
}

public record Actor(Guid Workspace, Guid? Id, string Name, string Role);
public record Credentials(string Username, string Password);
public record Session(string ModelProvider, string DisplayName, string Role, string Csrf, string[] References, string SmsMode);

public static class Sessions
{
    const string Cookie = "otterpost_session";
    [DllImport("libsodium", CallingConvention = CallingConvention.Cdecl)]
    static extern int crypto_pwhash_str_verify([MarshalAs(UnmanagedType.LPUTF8Str)] string hash, byte[] password, ulong length);

    static string Token(HttpContext ctx) => ctx.Request.Cookies[Cookie] ?? "";
    static string Csrf(string token) => Convert.ToHexStringLower(Wire.Hash("csrf:" + token));
    public static async Task<Actor> Identify(HttpContext ctx, NpgsqlConnection db, string? role = null)
    {
        var token = Token(ctx);
        var actor = await db.QuerySingleOrDefaultAsync("""
            SELECT a.workspace_id AS workspace,a.id,a.display_name AS name,a.role
            FROM web_sessions s JOIN accounts a ON (a.workspace_id,a.id)=(s.workspace_id,s.account_id)
            WHERE token_hash=@hash AND expires_at>now()
            """, new { hash = Wire.Hash(token) }) ?? throw new Problem(401, "Sign in first.");
        Require((role == null || actor.role == role) && (ctx.Request.Method != "POST" ||
            Wire.Equal(ctx.Request.Headers["X-CSRF-Token"].ToString(), Csrf(token))), "Access denied.", 403);
        return new Actor(actor.workspace, actor.id, actor.name, actor.role);
    }
    static async Task<Session> Describe(Actor actor, string token, NpgsqlConnection db, IConfiguration config, ISmsGateway sms) =>
        new(config["MODEL_PROVIDER"] ?? "scripted", actor.Name, actor.Role, Csrf(token),
            (await db.QueryAsync<string>("""
                SELECT DISTINCT s.reference FROM shipments s JOIN cases c ON c.workspace_id=s.workspace_id AND c.shipment_id=s.id
                WHERE s.workspace_id=@Workspace AND (@Role='operator' OR s.customer_id=@Id) ORDER BY 1
                """, actor)).ToArray(), sms.Mode);

    public static void Map(WebApplication app)
    {
        app.MapPost("/api/session/login", async (Credentials input, HttpContext ctx, Accounts accounts, NpgsqlConnection db, IConfiguration config, ISmsGateway sms) =>
        {
            Require(ctx.Request.Headers["X-OtterPost-Login"] == "local", "Use the local sign-in form.", 403);
            Require(input.Username is { Length: > 0 and <= 60 } && input.Password is { Length: > 0 and <= 256 }, "Invalid credentials.", 422);
            var user = await accounts.Users.AsNoTracking().OrderByDescending(x => x.username == input.Username).FirstAsync();
            var bytes = Encoding.UTF8.GetBytes(input.Password);
            Require(crypto_pwhash_str_verify(user.password_hash, bytes, (ulong)bytes.Length) == 0 && user.username == input.Username, "Invalid username or password.", 401);
            var token = Convert.ToHexStringLower(RandomNumberGenerator.GetBytes(32));
            await db.ExecuteAsync("""
                DELETE FROM web_sessions WHERE expires_at<=now() OR token_hash=@old;
                INSERT INTO web_sessions(workspace_id,account_id,token_hash,expires_at) VALUES (@workspace_id,@id,@hash,now()+interval '8 hours')
                """, new { user.workspace_id, user.id, hash = Wire.Hash(token), old = Wire.Hash(Token(ctx)) });
            ctx.Response.Cookies.Append(Cookie, token, new CookieOptions { HttpOnly = true, Secure = ctx.Request.IsHttps, SameSite = SameSiteMode.Strict, Path = "/", MaxAge = TimeSpan.FromHours(8) });
            return await Describe(new(user.workspace_id, user.id, user.display_name, user.role), token, db, config, sms);
        });
        app.MapGet("/api/session", async (HttpContext ctx, NpgsqlConnection db, IConfiguration config, ISmsGateway sms) =>
            await Describe(await Identify(ctx, db), Token(ctx), db, config, sms));
        app.MapPost("/api/session/logout", async (HttpContext ctx, NpgsqlConnection db) =>
        {
            await Identify(ctx, db);
            await db.ExecuteAsync("DELETE FROM web_sessions WHERE token_hash=@hash", new { hash = Wire.Hash(Token(ctx)) });
            ctx.Response.Cookies.Delete(Cookie);
            return Results.NoContent();
        });
        app.MapGet("/api/events", Stream);
    }

    static async Task Stream(HttpContext ctx, NpgsqlConnection db)
    {
        var actor = await Identify(ctx, db);
        var cancel = ctx.RequestAborted;
        var res = ctx.Response;
        res.ContentType = "text/event-stream";
        var cursor = long.TryParse(ctx.Request.Headers["Last-Event-ID"], out var value) ? value : -1;
        async Task Emit(string kind, object row)
        {
            await res.WriteAsync($"id: {cursor}\nevent: {kind}\ndata: {JsonSerializer.Serialize(row, Wire.Json)}\n\n", cancel);
            await res.Body.FlushAsync(cancel);
        }
        while (!cancel.IsCancellationRequested)
        {
            try { await Identify(ctx, db); }
            catch (Problem) { await Emit("expired", new { }); return; }
            var head = await db.ExecuteScalarAsync<long>("SELECT position FROM stream_heads WHERE workspace_id=@Workspace AND account_id=@Id", actor);
            if (cursor < 0 || cursor > head || head - cursor > 128) { cursor = head; await Emit("snapshot", new { }); }
            else if (head > cursor)
            {
                var rows = (await db.QueryAsync("""
                    SELECT e.position,t.sequence,t.source,t.body,t.occurred_at,s.reference
                    FROM stream_events e LEFT JOIN timeline t USING(workspace_id,case_id,sequence)
                    LEFT JOIN cases c ON c.workspace_id=t.workspace_id AND c.id=t.case_id
                    LEFT JOIN shipments s ON s.workspace_id=c.workspace_id AND s.id=c.shipment_id
                    WHERE e.workspace_id=@Workspace AND e.account_id=@Id AND position>@cursor AND position<=@head
                    AND (e.case_id IS NULL OR @Role='operator' OR (t.audience='shared' AND s.customer_id=@Id))
                    ORDER BY position
                    """, new { actor.Workspace, actor.Id, actor.Role, cursor, head })).ToList();
                if (rows.Count != head - cursor) { cursor = head; await Emit("snapshot", new { }); }
                foreach (var row in rows.Where(x => x.position > cursor))
                {
                    cursor = row.position;
                    if (row.sequence == null) await Emit("clock", new { });
                    else await Emit("timeline", row);
                }
            }
            await Task.Delay(350, cancel);
        }
    }
}
