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
-- Versions 1 to 4 held the retired pilot. Its tables stay in place so old workspaces keep their
-- history, and nothing reads them. One document per parcel, its command receipts and Otto's turns.
SELECT NOT EXISTS(SELECT FROM migrations WHERE version=5) AS cases \gset
\if :cases
CREATE TABLE otto_cases (
 workspace_id uuid NOT NULL, reference text NOT NULL,
 customer_id uuid NOT NULL, customer_name text NOT NULL,
 revision bigint NOT NULL DEFAULT 0, document jsonb NOT NULL,
 lease uuid, lease_until timestamptz, retry_at timestamptz, failures int NOT NULL DEFAULT 0,
 PRIMARY KEY(workspace_id,reference)
);
CREATE TABLE otto_receipts (
 request_id uuid PRIMARY KEY, workspace_id uuid NOT NULL, reference text NOT NULL,
 actor_id uuid NOT NULL, fingerprint text NOT NULL, result jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 FOREIGN KEY(workspace_id,reference) REFERENCES otto_cases ON DELETE CASCADE
);
CREATE TABLE otto_turns (
 id uuid PRIMARY KEY, workspace_id uuid NOT NULL, reference text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(), clock_at timestamptz NOT NULL,
 outcome text NOT NULL CHECK(outcome IN ('committed','superseded','failed')), trace jsonb NOT NULL,
 FOREIGN KEY(workspace_id,reference) REFERENCES otto_cases ON DELETE CASCADE
);
CREATE INDEX turns_by_case ON otto_turns(workspace_id,reference,created_at DESC);
INSERT INTO migrations(version) VALUES(5);
\endif
-- Real texts. No body or number is kept here, except a reply still waiting for its parcel.
-- These rows have no link to a case, so a demo reset keeps the spend, the opt-outs and the SIDs.
SELECT NOT EXISTS(SELECT FROM migrations WHERE version=6) AS texts \gset
\if :texts
CREATE TABLE texts (
 id uuid PRIMARY KEY, workspace_id uuid NOT NULL, reference text NOT NULL, customer_id uuid NOT NULL,
 segments int NOT NULL CHECK(segments>0), sid text UNIQUE,
 status text NOT NULL CHECK(status IN ('submitting','uncertain','queued','sent','delivered','failed')),
 billing_day date NOT NULL DEFAULT (now() AT TIME ZONE 'UTC')::date,
 created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX texts_by_day ON texts(billing_day);
CREATE TABLE text_inbound (
 sid text PRIMARY KEY, customer_id uuid NOT NULL, body text,
 received_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE text_optouts (
 customer_id uuid PRIMARY KEY, created_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO migrations(version) VALUES(6);
\endif
-- What is waiting to wake Otto, and which texts are waiting to be sent. Both are written in the
-- same transaction as the case, and rows are kept once closed so a promise can be followed through.
SELECT NOT EXISTS(SELECT FROM migrations WHERE version=7) AS queues \gset
\if :queues
CREATE TABLE otto_inbox (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 workspace_id uuid NOT NULL, reference text NOT NULL,
 kind text NOT NULL, detail text NOT NULL, about jsonb NOT NULL,
 status text NOT NULL DEFAULT 'waiting' CHECK(status IN ('waiting','handled','dropped','passed_on')),
 turn_id uuid REFERENCES otto_turns,
 clock_at timestamptz NOT NULL, received_at timestamptz NOT NULL DEFAULT now(), closed_at timestamptz,
 CHECK((status='waiting')=(closed_at IS NULL)), CHECK((status='handled')=(turn_id IS NOT NULL)),
 FOREIGN KEY(workspace_id,reference) REFERENCES otto_cases ON DELETE CASCADE
);
CREATE INDEX inbox_waiting ON otto_inbox(workspace_id,reference,id) WHERE status='waiting';
CREATE TABLE otto_outbox (
 id uuid PRIMARY KEY, workspace_id uuid NOT NULL, reference text NOT NULL,
 message int NOT NULL, turn_id uuid REFERENCES otto_turns,
 status text NOT NULL DEFAULT 'waiting'
  CHECK(status IN ('waiting','sending','done','uncertain','dropped')),
 clock_at timestamptz NOT NULL, written_at timestamptz NOT NULL DEFAULT now(),
 claimed_until timestamptz, closed_at timestamptz,
 CHECK((status='sending')=(claimed_until IS NOT NULL)),
 CHECK((status IN ('waiting','sending'))=(closed_at IS NULL)),
 FOREIGN KEY(workspace_id,reference) REFERENCES otto_cases ON DELETE CASCADE
);
CREATE INDEX outbox_due ON otto_outbox(written_at) WHERE status IN ('waiting','sending');
INSERT INTO migrations(version) VALUES(7);
\endif
GRANT USAGE ON SCHEMA application TO portal_app;
GRANT SELECT,INSERT,UPDATE ON ALL TABLES IN SCHEMA application TO portal_app;
GRANT DELETE ON commands,sessions TO portal_app;
REVOKE INSERT,UPDATE ON migrations FROM portal_app;
