SET LOCAL search_path = otterpost;

-- The simulator writes the provider's state. Only a successful HTTP poll can
-- move this evidence into OtterPost's shipment and advance its local cursor.
CREATE TABLE partner_feed (
    workspace_id uuid,
    shipment_id uuid,
    revision bigint NOT NULL DEFAULT 0,
    scan jsonb,
    available_at timestamptz,
    offline boolean NOT NULL DEFAULT false,
    PRIMARY KEY (workspace_id,shipment_id),
    FOREIGN KEY (workspace_id,shipment_id) REFERENCES shipments ON DELETE CASCADE
);
CREATE TABLE tracking (
    workspace_id uuid,
    shipment_id uuid,
    last_cursor bigint NOT NULL DEFAULT 0,
    next_poll_at timestamptz NOT NULL,
    last_poll_at timestamptz,
    poll_count bigint NOT NULL DEFAULT 0,
    last_outcome text,
    claim_token uuid,
    lease_until timestamptz,
    failures integer NOT NULL DEFAULT 0,
    retry_at timestamptz,
    PRIMARY KEY (workspace_id,shipment_id),
    FOREIGN KEY (workspace_id,shipment_id) REFERENCES shipments ON DELETE CASCADE
);
CREATE INDEX due_polls ON tracking (next_poll_at);

-- Use UTC boundaries even on the two days with a London offset change.
CREATE FUNCTION next_poll(instant timestamptz) RETURNS timestamptz
LANGUAGE sql IMMUTABLE RETURN
    date_bin(interval '5 minutes',instant,timestamptz '2000-01-01 00:00+00') + interval '5 minutes';

CREATE FUNCTION start_tracking() RETURNS trigger LANGUAGE plpgsql
SET search_path = otterpost, pg_temp AS $$
BEGIN
    INSERT INTO tracking (workspace_id,shipment_id,next_poll_at)
    SELECT NEW.workspace_id,NEW.id,next_poll(clock_at) FROM workspaces WHERE id=NEW.workspace_id;
    RETURN NEW;
END
$$;
CREATE TRIGGER track_shipment AFTER INSERT ON shipments
    FOR EACH ROW EXECUTE FUNCTION start_tracking();
INSERT INTO tracking (workspace_id,shipment_id,next_poll_at)
SELECT s.workspace_id,s.id,next_poll(w.clock_at) FROM shipments s JOIN workspaces w ON w.id=s.workspace_id;

-- A material pull is applied synchronously under the case lock, just like push.
ALTER TABLE courier_scans ADD COLUMN event_type text GENERATED ALWAYS AS (
    CASE WHEN source='partner' AND outcome='applied' THEN 'tracking.changed' END
) STORED;

-- Subtract eight hours in *local wall time* before taking the date. The latest
-- eligible day can be yesterday even when the UTC offset changed overnight.
CREATE FUNCTION review_day(instant timestamptz) RETURNS date
LANGUAGE sql IMMUTABLE RETURN
    ((instant AT TIME ZONE 'Europe/London') - interval '8 hours')::date;
CREATE FUNCTION review_at(day_of_review date) RETURNS timestamptz
LANGUAGE sql IMMUTABLE RETURN
    (day_of_review + time '08:00') AT TIME ZONE 'Europe/London';

ALTER TABLE inbox ADD COLUMN review_date date;
ALTER TABLE inbox DROP CONSTRAINT valid_wakeup;
ALTER TABLE inbox ADD CONSTRAINT valid_wakeup CHECK (
    ((event_type='review.due') = (review_date IS NOT NULL)) AND (
       (event_type IN ('customer.message','customer.followup_requested')
         AND actor_id IS NOT NULL AND commitment_id IS NULL)
    OR (event_type='followup.due' AND source='scheduler' AND actor_id IS NULL
         AND commitment_id IS NOT NULL AND generation IS NOT NULL)
    OR (event_type='review.due' AND source='scheduler' AND actor_id IS NULL
         AND commitment_id IS NULL AND generation IS NULL AND occurred_at=review_at(review_date))
    )
);
CREATE UNIQUE INDEX one_morning_review ON inbox (workspace_id,case_id,review_date)
    WHERE event_type='review.due';
