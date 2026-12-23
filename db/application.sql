\set ON_ERROR_STOP on
CREATE SCHEMA IF NOT EXISTS application;
SET LOCAL search_path=application;
DO $$ BEGIN
 IF NOT EXISTS(SELECT FROM pg_roles WHERE rolname='portal_app') THEN
   CREATE ROLE portal_app LOGIN PASSWORD 'local-portal';
 END IF;
END $$;
ALTER ROLE portal_app SET search_path=application;
CREATE TABLE IF NOT EXISTS migrations(version integer PRIMARY KEY, installed_at timestamptz DEFAULT now());
SELECT NOT EXISTS (SELECT FROM migrations WHERE version=1) AS install_portal \gset
\if :install_portal
CREATE TABLE sessions (
 token_hash bytea PRIMARY KEY, bearer text NOT NULL, account_id uuid NOT NULL,
 workspace_id uuid NOT NULL, role text NOT NULL, expires_at timestamptz NOT NULL
);
CREATE TABLE commands (
 workspace_id uuid NOT NULL, case_id uuid NOT NULL, request_id uuid PRIMARY KEY,
 reference text, assignment bigint, upstream_id uuid NOT NULL UNIQUE, command jsonb NOT NULL, receipt jsonb, trace_id uuid,
 created_at timestamptz DEFAULT now()
);
CREATE TABLE activity (
 position bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 workspace_id uuid NOT NULL, case_id uuid NOT NULL, sequence bigint,
 receipt_id uuid, trace_id uuid, decision boolean NOT NULL DEFAULT false,
 source text, body text, occurred_at timestamptz, failed boolean DEFAULT false,
 UNIQUE(workspace_id,case_id,sequence)
);
CREATE TABLE ratings (
 workspace_id uuid NOT NULL, case_id uuid NOT NULL, decision_sequence bigint NOT NULL,
 actor_id uuid NOT NULL, request_id uuid UNIQUE NOT NULL, receipt_id uuid UNIQUE NOT NULL,
 rating text NOT NULL CHECK(rating IN ('helpful','needs_review')), comment text, result jsonb,
 PRIMARY KEY(workspace_id,case_id,decision_sequence)
);
CREATE TABLE approvals(
 workspace_id uuid NOT NULL,case_id uuid NOT NULL,task_id uuid PRIMARY KEY,handle text NOT NULL
);
CREATE TABLE relay (
 id uuid PRIMARY KEY, arrival bigint GENERATED ALWAYS AS IDENTITY, case_id uuid NOT NULL,
 envelope jsonb NOT NULL, attempts int DEFAULT 0, retry_at timestamptz DEFAULT now(),
 delivered_at timestamptz, handled boolean DEFAULT false
);
CREATE INDEX pending_relay ON relay(retry_at) WHERE delivered_at IS NULL;
INSERT INTO migrations(version) VALUES(1);
\endif
SELECT NOT EXISTS (SELECT FROM migrations WHERE version=2) AS trace_links \gset
\if :trace_links
ALTER TABLE activity ADD COLUMN trace_url text;
INSERT INTO migrations(version) VALUES(2);
\endif
SELECT NOT EXISTS(SELECT FROM migrations WHERE version=3) AS recovery \gset
\if :recovery
ALTER TABLE relay ADD COLUMN parked boolean NOT NULL DEFAULT false,
    ADD COLUMN traceparent text, ADD COLUMN received_at timestamptz NOT NULL DEFAULT now();
ALTER TABLE commands ADD COLUMN traceparent text, ADD COLUMN rejected_at timestamptz,
    ADD COLUMN reconcile_at timestamptz DEFAULT now()+interval '30 seconds';
ALTER TABLE activity ADD COLUMN failure_id uuid UNIQUE, ADD COLUMN resolved_at timestamptz;
INSERT INTO migrations(version) VALUES(3);
\endif
GRANT USAGE ON SCHEMA application TO portal_app;
GRANT SELECT,INSERT,UPDATE ON ALL TABLES IN SCHEMA application TO portal_app;
GRANT DELETE ON commands,sessions TO portal_app;
REVOKE INSERT,UPDATE ON migrations FROM portal_app;
