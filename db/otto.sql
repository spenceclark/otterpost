-- Independent Otto migrations after the one-time v7 transfer.
\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(1049);
SET LOCAL search_path=otto;
CREATE TABLE IF NOT EXISTS migrations(version integer PRIMARY KEY, installed_at timestamptz DEFAULT now());
SELECT NOT EXISTS (SELECT FROM migrations WHERE version=1) AS first \gset
\if :first
    ALTER TABLE batches ADD COLUMN command jsonb, ADD COLUMN receipt jsonb;
    ALTER TABLE inbox ADD COLUMN assignment bigint NOT NULL DEFAULT 1;
    ALTER TABLE inbox ADD COLUMN case_version bigint NOT NULL DEFAULT 1;
    ALTER TABLE inbox ADD COLUMN arrival bigint GENERATED ALWAYS AS IDENTITY;
    -- The two producers have independent sequence spaces.
    ALTER TABLE inbox DROP CONSTRAINT inbox_workspace_id_case_id_sequence_key;
    INSERT INTO migrations(version) VALUES (1);
\endif
SELECT NOT EXISTS(SELECT FROM migrations WHERE version=2) AS private_notes \gset
\if :private_notes
    CREATE TABLE case_notes(
      workspace_id uuid NOT NULL, case_id uuid NOT NULL, assignment bigint NOT NULL,
      id uuid PRIMARY KEY, author text NOT NULL, body text NOT NULL, evidence_id uuid NOT NULL,
      verified boolean NOT NULL, created_at timestamptz NOT NULL,
      expires_at timestamptz, supersedes uuid UNIQUE REFERENCES case_notes
    );
    INSERT INTO migrations(version) VALUES(2);
\endif
SELECT NOT EXISTS(SELECT FROM migrations WHERE version=3) AS timers \gset
\if :timers
    CREATE TABLE private_checks(
      workspace_id uuid NOT NULL, case_id uuid NOT NULL, commitment_id uuid NOT NULL,
      generation bigint NOT NULL, assignment bigint NOT NULL, due_at timestamptz NOT NULL,
      id uuid UNIQUE NOT NULL DEFAULT gen_random_uuid(),
      status text NOT NULL DEFAULT 'waiting' CHECK(status IN ('waiting','admitted','duplicate','superseded','unresolved')),
      reads integer NOT NULL DEFAULT 0, retry_at timestamptz NOT NULL DEFAULT now(),
      checked_at timestamptz,
      PRIMARY KEY(workspace_id,case_id,commitment_id,generation)
    );
    CREATE INDEX waiting_checks ON private_checks(retry_at,due_at) WHERE status='waiting';
    -- Existing confirmed v12 receipts can also predate the scheduler rollout.
    INSERT INTO private_checks(workspace_id,case_id,commitment_id,generation,assignment,due_at)
    SELECT workspace_id,case_id,(receipt->>'commitment_id')::uuid,(receipt->>'generation')::bigint,
      (receipt->>'assignment')::bigint,(receipt->>'due_at')::timestamptz FROM batches
    WHERE status='committed' AND command->>'action'='schedule'
      AND receipt->>'commitment_id' IS NOT NULL ON CONFLICT DO NOTHING;
    INSERT INTO migrations(version) VALUES(3);
\endif
SELECT NOT EXISTS(SELECT FROM migrations WHERE version=4) AS recovery \gset
\if :recovery
    ALTER TABLE private_checks ADD COLUMN due_attempts integer NOT NULL DEFAULT 0,
      ADD COLUMN unknown_reads integer NOT NULL DEFAULT 0,
      ADD COLUMN claim_version bigint NOT NULL DEFAULT 0;
    ALTER TABLE private_checks DROP CONSTRAINT private_checks_pkey,
      ADD PRIMARY KEY(workspace_id,case_id,commitment_id,generation,assignment);
    DROP INDEX one_timer_occurrence;
    CREATE UNIQUE INDEX one_timer_occurrence ON inbox(workspace_id,commitment_id,generation,assignment)
      WHERE event_type='followup.due';
    ALTER TABLE batches ADD COLUMN reported_at timestamptz;
    INSERT INTO migrations(version) VALUES(4);
\endif
GRANT USAGE ON SCHEMA otto TO otto_app;
GRANT SELECT,INSERT,UPDATE ON ALL TABLES IN SCHEMA otto TO otto_app;
REVOKE INSERT,UPDATE ON migrations FROM otto_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA otto TO otto_app;
ALTER ROLE otto_app SET search_path=otto;
COMMIT;
