SET LOCAL search_path = otterpost;

ALTER TABLE shipments ADD COLUMN scan_status text NOT NULL DEFAULT 'out_for_delivery'
    CHECK (scan_status IN ('out_for_delivery','attempt_failed','delivered'));
ALTER TABLE shipments ADD COLUMN scan_at timestamptz;
UPDATE shipments SET scan_status='delivered',scan_at=delivered_at WHERE delivered_at IS NOT NULL;
ALTER TABLE cases ADD COLUMN review_reason text CHECK (review_reason IN ('access','conflict'));

CREATE TABLE courier_scans (
    workspace_id uuid,
    source text NOT NULL,
    event_id uuid NOT NULL,
    case_id uuid NOT NULL,
    status text NOT NULL,
    occurred_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    outcome text NOT NULL CHECK (outcome IN ('applied','stale','unchanged','conflict')),
    duplicates integer NOT NULL DEFAULT 0,
    PRIMARY KEY (workspace_id,source,event_id),
    FOREIGN KEY (workspace_id,case_id) REFERENCES cases ON DELETE CASCADE
);

-- Keep independent positions for each account. Updating an ordinary row serialises
-- concurrent writers until commit. A sequence alone could expose event 12 before 11.
CREATE TABLE stream_heads (
    workspace_id uuid,
    account_id uuid,
    position bigint NOT NULL,
    PRIMARY KEY (workspace_id,account_id),
    FOREIGN KEY (workspace_id,account_id) REFERENCES accounts ON DELETE CASCADE
);
CREATE TABLE stream_events (
    workspace_id uuid,
    account_id uuid,
    position bigint,
    case_id uuid,
    sequence bigint,
    PRIMARY KEY (workspace_id,account_id,position),
    FOREIGN KEY (workspace_id,account_id) REFERENCES stream_heads ON DELETE CASCADE,
    FOREIGN KEY (workspace_id,case_id,sequence) REFERENCES timeline ON DELETE CASCADE
);

CREATE FUNCTION publish_change() RETURNS trigger LANGUAGE plpgsql
SET search_path = otterpost, pg_temp AS $$
DECLARE
    workspace uuid;
    recipient uuid;
    investigation uuid;
    entry bigint;
BEGIN
    -- A workspace clock tick has no timeline body and is visible to everyone.
    IF TG_TABLE_NAME = 'timeline' THEN
        workspace := NEW.workspace_id;
        investigation := NEW.case_id;
        entry := NEW.sequence;
        IF NEW.audience = 'shared' THEN
            SELECT s.customer_id INTO recipient FROM cases c JOIN shipments s
              ON (s.workspace_id,s.id)=(c.workspace_id,c.shipment_id)
              WHERE c.workspace_id=NEW.workspace_id AND c.id=investigation;
        END IF;
    ELSE
        workspace := NEW.id;
    END IF;

    WITH advanced AS (
        INSERT INTO stream_heads (workspace_id, account_id, position)
        SELECT workspace_id,id,1 FROM accounts
        WHERE workspace_id=workspace
          AND (investigation IS NULL OR role='operator' OR id=recipient)
        ORDER BY role DESC,id
        ON CONFLICT (workspace_id,account_id) DO UPDATE SET position=stream_heads.position+1
        RETURNING workspace_id,account_id,position
    )
    INSERT INTO stream_events (workspace_id,account_id,position,case_id,sequence)
    SELECT workspace_id,account_id,position,investigation,entry FROM advanced;
    RETURN NEW;
END
$$;
CREATE TRIGGER publish_entry AFTER INSERT ON timeline
    FOR EACH ROW EXECUTE FUNCTION publish_change();
CREATE TRIGGER publish_clock AFTER UPDATE OF clock_at ON workspaces
    FOR EACH ROW WHEN (NEW.clock_at IS DISTINCT FROM OLD.clock_at) EXECUTE FUNCTION publish_change();
