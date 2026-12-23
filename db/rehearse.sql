-- Standalone v7 -> split -> Dispatch drill. Refuse an existing operations database.
\set ON_ERROR_STOP on
DO $$ BEGIN
    IF to_regnamespace('otterpost') IS NOT NULL THEN RAISE EXCEPTION 'Use an empty disposable database'; END IF;
END $$;
BEGIN;
CREATE SCHEMA otterpost;
CREATE TABLE otterpost.migrations(version int PRIMARY KEY,installed_at timestamptz DEFAULT now());
\ir migrations/001_promise.sql
\ir migrations/002_access.sql
\ir migrations/003_processing.sql
\ir migrations/004_decisions.sql
\ir migrations/005_inference.sql
\ir migrations/006_desk.sql
\ir migrations/007_tracking.sql
INSERT INTO migrations(version) SELECT generate_series(1,7);
\ir seed.sql
UPDATE cases SET sms_consent=true,control_version=17 WHERE id='30000000-0000-4000-8000-000000000001';
INSERT INTO commitments(workspace_id,case_id,due_at,purpose,status,generation)
SELECT workspace_id,id,'2026-12-21 18:30+00','delay_sms','scheduled',3 FROM cases WHERE sms_consent;
INSERT INTO case_sessions(workspace_id,case_id,generation) SELECT workspace_id,id,1 FROM cases;
CREATE TEMP TABLE old_threads AS SELECT thread_id FROM case_sessions;
CREATE TEMP TABLE old_deadline AS SELECT id,case_id,workspace_id,generation,due_at,status FROM commitments;
CREATE TEMP TABLE expected_task(id uuid,case_id uuid,status text,expires_at timestamptz);
\if :{?with_v8_task}
    -- Historical fixture only. All inserts precede the actual upgrade.
    CREATE ROLE otterpost_app LOGIN PASSWORD 'local-demo';
    CREATE SCHEMA checkpoints;
    \ir migrations/008_platform.sql
    INSERT INTO otterpost.migrations(version) VALUES (8);
    WITH added AS (
        INSERT INTO tasks(workspace_id,case_id,kind,status,expires_at,version)
        SELECT workspace_id,id,'access','open','2026-12-21 14:30Z',control_version
        FROM cases WHERE id='30000000-0000-4000-8000-000000000002'
        RETURNING id,case_id,status,expires_at
    ) INSERT INTO expected_task SELECT * FROM added;
    DO $$ BEGIN IF (SELECT count(*) FROM expected_task)<>1 THEN RAISE EXCEPTION 'Missing v8 task'; END IF; END $$;
\endif
COMMIT;
\set fresh false
\ir bootstrap.sql
DO $$ BEGIN
    IF EXISTS(TABLE old_threads EXCEPT SELECT thread_id FROM otto.case_sessions)
    OR EXISTS(TABLE old_deadline EXCEPT SELECT id,case_id,workspace_id,generation,due_at,status FROM otterpost.commitments)
    OR (SELECT count(*) FROM otterpost.cases WHERE control_version=17)<>1
    OR (SELECT count(*) FROM otterpost.timeline)<>3
    OR (SELECT max(version) FROM otterpost.migrations)<>12
    OR EXISTS(SELECT FROM otterpost.cases WHERE sms_enrollment <> 'simulated')
    OR EXISTS(SELECT FROM otterpost.sms_segment_spend)
    OR EXISTS(SELECT FROM otterpost.sms_inbound)
    OR EXISTS(SELECT FROM otterpost.cases WHERE dispute_open OR dispute_resolved_at IS NOT NULL)
    OR EXISTS(SELECT FROM application.ratings)
    OR EXISTS(TABLE expected_task EXCEPT SELECT id,case_id,status,expires_at FROM otterpost.tasks)
    OR (SELECT count(*) FROM otterpost.tasks)<>(SELECT count(*) FROM expected_task)
    OR has_schema_privilege('otto_app','otterpost','USAGE')
    OR has_schema_privilege('otto_setup','otterpost','USAGE')
    OR has_schema_privilege('otterpost_app','otto','USAGE')
    THEN RAISE EXCEPTION 'Migration comparison failed'; END IF;
END $$;
