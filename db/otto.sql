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
GRANT USAGE ON SCHEMA otto TO otto_app;
GRANT SELECT,INSERT,UPDATE ON ALL TABLES IN SCHEMA otto TO otto_app;
REVOKE INSERT,UPDATE ON migrations FROM otto_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA otto TO otto_app;
ALTER ROLE otto_app SET search_path=otto;
COMMIT;
