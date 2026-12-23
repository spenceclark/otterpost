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

public record Actor(Guid Workspace, Guid? Id, string Name, string Role, string[]? Permissions = null);
public record Credentials(string Username, string Password);
public static class Principals
{
    [DllImport("libsodium", CallingConvention = CallingConvention.Cdecl)]
    static extern int crypto_pwhash_str_verify([MarshalAs(UnmanagedType.LPUTF8Str)] string hash, byte[] password, ulong length);

    static byte[] Token(HttpContext ctx)
    {
        var header = ctx.Request.Headers.Authorization.ToString();
        Require(header.StartsWith("Bearer ", StringComparison.Ordinal), "Token required.", 401);
        return Wire.Hash(header[7..]);
    }
    public static async Task<Actor> Identify(HttpContext ctx, NpgsqlConnection db, string? role = null)
    {
        var a = await db.QuerySingleOrDefaultAsync("""
            SELECT a.workspace_id,a.id,a.display_name,a.role,a.permissions FROM access_tokens s JOIN accounts a
            ON (a.workspace_id,a.id)=(s.workspace_id,s.account_id)
            WHERE token_hash=@hash AND expires_at>now() AND NOT a.suspended
            """, new { hash = Token(ctx) }) ?? throw new Problem(401, "Token expired or suspended.");
        Require(role == null || a.role == role, "Access denied.", 403);
        return new Actor(a.workspace_id, a.id, a.display_name, a.role, a.permissions);
    }

    public static void Map(WebApplication app)
    {
        app.MapPost("/api/v1/tokens", async (Credentials input, Accounts accounts, NpgsqlConnection db) =>
        {
            Require(input.Username is { Length: > 0 and <= 60 } && input.Password is { Length: > 0 and <= 256 }, "Invalid credentials.", 422);
            var user = await accounts.Users.AsNoTracking().Where(x => x.role != "service").OrderByDescending(x => x.username == input.Username).FirstAsync();
            var bytes = Encoding.UTF8.GetBytes(input.Password);
            Require(crypto_pwhash_str_verify(user.password_hash, bytes, (ulong)bytes.Length) == 0 && user.username == input.Username, "Invalid username or password.", 401);
            var token = Convert.ToHexStringLower(RandomNumberGenerator.GetBytes(32));
            await db.ExecuteAsync("""
                DELETE FROM access_tokens WHERE expires_at<=now();
                INSERT INTO access_tokens(workspace_id,account_id,token_hash,expires_at) VALUES (@workspace_id,@id,@hash,now()+interval '8 hours')
                """, new { user.workspace_id, user.id, hash = Wire.Hash(token) });
            return new { token, user.workspace_id, user.id, user.role };
        });
        app.MapDelete("/api/v1/tokens/current", async (HttpContext ctx, NpgsqlConnection db) =>
        {
            await db.ExecuteAsync("DELETE FROM access_tokens WHERE token_hash=@hash AND expires_at<>'infinity'", new { hash = Token(ctx) });
            return Results.NoContent();
        });
        app.MapGet("/api/v1/identity", async (HttpContext ctx, NpgsqlConnection db, ISmsGateway sms) =>
        {
            var actor = await Identify(ctx, db);
            var references = await db.QueryAsync<string>("""
                SELECT DISTINCT s.reference FROM shipments s JOIN cases c ON c.workspace_id=s.workspace_id AND c.shipment_id=s.id
                WHERE s.workspace_id=@Workspace AND (@Role='operator' OR (@Role='customer' AND s.customer_id=@Id)
                OR (@Role='service' AND c.owner=@Id::text AND c.resolved_at IS NULL)) ORDER BY 1
                """, actor);
            return new { actor, references, sms_mode = sms.Mode };
        });
        app.MapGet("/api/v1/changes", async (HttpContext ctx, NpgsqlConnection db, long after) =>
        {
            var actor = await Identify(ctx, db);
            Require(actor.Role != "service", "Use subscriptions.", 403);
            var head = await db.ExecuteScalarAsync<long>("SELECT position FROM stream_heads WHERE workspace_id=@Workspace AND account_id=@Id", actor);
            var rows = (await db.QueryAsync("""
                    SELECT e.position,t.sequence,t.source,t.body,t.occurred_at,s.reference
                    FROM stream_events e LEFT JOIN timeline t USING(workspace_id,case_id,sequence)
                    LEFT JOIN cases c ON c.workspace_id=t.workspace_id AND c.id=t.case_id
                    LEFT JOIN shipments s ON s.workspace_id=c.workspace_id AND s.id=c.shipment_id
                    WHERE e.workspace_id=@Workspace AND e.account_id=@Id AND position>@after AND position<=@head AND @after>=0 AND @after>=@head-128
                    AND (e.case_id IS NULL OR @Role='operator' OR (t.audience='shared' AND s.customer_id=@Id))
                    ORDER BY position
                    """, new { actor.Workspace, actor.Id, actor.Role, after, head })).ToList();
            return new { head, rows };
        });
    }
}
