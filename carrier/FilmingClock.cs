// Only the isolated single-backend filming image includes this clock.
// Real elapsed time drives the fictional workspace, never the spend ledger.
internal sealed class FilmingClock
{
    (Guid, long)? active;
    TimeSpan start;
    DateTime anchor;

    public DateTime Target(Guid id, long generation, DateTime now, DateTime due, TimeSpan elapsed)
    {
        if (active != (id, generation))
        {
            active = (id, generation);
            start = elapsed;
            anchor = now;
        }

        // Each full real second represents five simulated minutes. Cap at
        // the check so the tracking poller can settle before staff release.
        if (due <= now) return now;
        var delta = Math.Clamp((int)(elapsed - start).TotalSeconds, 0, 7 * 24 * 12);
        var candidate = anchor.AddMinutes(5 * delta);
        return candidate < now ? now : candidate < due ? candidate : due;
    }
}

public sealed partial class Desk
{
    internal async Task TickFilmingClock(FilmingClock clock)
    {
        // Called inside Timers under the workspace lock. Use the vendor's
        // existing Move operation so approval expiry and escalation still run.
        var current = await db.QueryFirstOrDefaultAsync<Parcel>("""
            SELECT w.id AS workspace, w.clock_at, f.id AS commitment_id, f.generation, f.due_at
            FROM workspaces w JOIN commitments f ON f.workspace_id=w.id
            JOIN cases c ON c.workspace_id=w.id AND c.id=f.case_id
            WHERE w.id=@Workspace AND f.status='scheduled' AND f.fired_at IS NULL
              AND c.resolved_at IS NULL AND c.sms_consent AND c.sms_enrollment=@EnrollmentId
            ORDER BY f.due_at, f.id LIMIT 1
            """, new { Workspace, Sms.EnrollmentId });
        if (current?.CommitmentId is not Guid id || current.DueAt is not DateTime due) return;
        var target = clock.Target(id, current.Generation, current.ClockAt, due,
            Stopwatch.GetElapsedTime(0));
        if (target > current.ClockAt) await Move(current, target);
    }
}
