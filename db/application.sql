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
-- What Otto knows about a customer across their parcels. Only an item in use keeps its words. The
-- row stays afterwards, so its number is never used again and Otto can't save it back from the
-- same message. There is no link to a case, because it outlasts the parcel it came from.
SELECT NOT EXISTS(SELECT FROM migrations WHERE version=8) AS customer_memory \gset
\if :customer_memory
CREATE TABLE customer_memory (
 workspace_id uuid NOT NULL, customer_id uuid NOT NULL, number int NOT NULL,
 reference text NOT NULL, message int NOT NULL, note text,
 state text NOT NULL DEFAULT 'active' CHECK(state IN ('active','replaced','deleted','withdrawn')),
 clock_at timestamptz NOT NULL, saved_at timestamptz NOT NULL DEFAULT now(),
 ended_clock_at timestamptz, ended_at timestamptz, ended_by text,
 PRIMARY KEY(workspace_id,customer_id,number),
 CHECK((state='active')=(note IS NOT NULL)), CHECK((state='active')=(ended_at IS NULL))
);
INSERT INTO migrations(version) VALUES(8);
\endif
-- How a depot works, and which depot handles each parcel. Logistics doesn't say. Every wording of a
-- fact is its own row, so what was approved can always be read back. Dates are the workspace's clock.
-- `reference` and `answer` point at the answer it came from. Only Dispatch ever sees those.
SELECT NOT EXISTS(SELECT FROM migrations WHERE version=9) AS business_facts \gset
\if :business_facts
CREATE TABLE depots (name text PRIMARY KEY);
INSERT INTO depots VALUES ('Bristol'),('Bromley'),('Croydon'),('Dartford'),('Exeter'),('Hull'),
 ('Inverness'),('Leeds'),('Norwich');
CREATE TABLE parcel_depots (
 workspace_id uuid NOT NULL, reference text NOT NULL, depot text REFERENCES depots,
 set_by text NOT NULL, clock_at timestamptz NOT NULL, PRIMARY KEY(workspace_id,reference)
);
CREATE TABLE business_facts (
 workspace_id uuid NOT NULL, number int NOT NULL, request_id uuid UNIQUE NOT NULL,
 depot text NOT NULL REFERENCES depots, fact text NOT NULL, source text NOT NULL,
 reference text, answer int, replaces int,
 state text NOT NULL CHECK(state IN ('draft','approved','rejected','withdrawn','replaced')),
 first_seen timestamptz NOT NULL, confirmed timestamptz NOT NULL, check_at timestamptz,
 written_by text NOT NULL, written timestamptz NOT NULL, approved_by text, approved timestamptz,
 ended_by text, ended timestamptz, revision int NOT NULL DEFAULT 1,
 PRIMARY KEY(workspace_id,number),
 CHECK((reference IS NULL)=(answer IS NULL)), CHECK((approved IS NULL)=(approved_by IS NULL)),
 CHECK(state<>'approved' OR (approved IS NOT NULL AND check_at IS NOT NULL)),
 CHECK((state IN ('draft','approved'))=(ended IS NULL)), CHECK((ended IS NULL)=(ended_by IS NULL))
);
CREATE INDEX facts_in_use ON business_facts(workspace_id,depot) WHERE state='approved';
INSERT INTO migrations(version) VALUES(9);
\endif
-- The overnight review. `answers_read` is how far it has got: an answer is in there once, saved with
-- whatever came of it. `fact_evidence` is what an answer had to do with a fact, for people to weigh.
SELECT NOT EXISTS(SELECT FROM migrations WHERE version=10) AS overnight_review \gset
\if :overnight_review
CREATE TABLE review_runs (
 id uuid PRIMARY KEY, position bigint GENERATED ALWAYS AS IDENTITY, workspace_id uuid NOT NULL,
 night timestamptz, asked_by text, clock_at timestamptz NOT NULL,
 state text NOT NULL DEFAULT 'waiting' CHECK(state IN ('waiting','running','done','failed')),
 attempts int NOT NULL DEFAULT 0, lease uuid, lease_until timestamptz, retry_at timestamptz,
 answers int NOT NULL DEFAULT 0, found jsonb NOT NULL DEFAULT '[]', left_out jsonb NOT NULL DEFAULT '[]',
 model text, cost_usd numeric NOT NULL DEFAULT 0, seconds numeric NOT NULL DEFAULT 0, error text,
 created_at timestamptz NOT NULL DEFAULT now(), revision int NOT NULL DEFAULT 1,
 UNIQUE(workspace_id,night), CHECK((night IS NULL)<>(asked_by IS NULL))
);
CREATE UNIQUE INDEX one_review_at_a_time ON review_runs(workspace_id) WHERE state IN ('waiting','running');
CREATE TABLE answers_read (
 workspace_id uuid NOT NULL, reference text NOT NULL, answer int NOT NULL,
 run uuid NOT NULL REFERENCES review_runs, PRIMARY KEY(workspace_id,reference,answer)
);
CREATE TABLE fact_evidence (
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, workspace_id uuid NOT NULL, number int NOT NULL,
 kind text NOT NULL CHECK(kind IN ('source','supports','contradicts','again')),
 reference text NOT NULL, answer int NOT NULL, draft int, run uuid NOT NULL REFERENCES review_runs,
 clock_at timestamptz NOT NULL, settled_by text,
 FOREIGN KEY(workspace_id,number) REFERENCES business_facts, FOREIGN KEY(workspace_id,draft) REFERENCES business_facts
);
INSERT INTO migrations(version) VALUES(10);
\endif
-- What the review couldn't tell from an answer, for whoever decides on the draft.
SELECT NOT EXISTS(SELECT FROM migrations WHERE version=11) AS review_question \gset
\if :review_question
ALTER TABLE business_facts ADD COLUMN question text;
INSERT INTO migrations(version) VALUES(11);
\endif
GRANT USAGE ON SCHEMA application TO portal_app;
GRANT SELECT,INSERT,UPDATE ON ALL TABLES IN SCHEMA application TO portal_app;
GRANT DELETE ON commands,sessions TO portal_app;
REVOKE INSERT,UPDATE ON migrations,depots FROM portal_app;
-- The application can move a fact on, but can't reword one or change where it came from.
REVOKE UPDATE ON business_facts FROM portal_app;
GRANT UPDATE(state,confirmed,check_at,approved_by,approved,ended_by,ended,revision) ON business_facts TO portal_app;
REVOKE UPDATE ON answers_read,fact_evidence FROM portal_app;
GRANT UPDATE(settled_by) ON fact_evidence TO portal_app;
