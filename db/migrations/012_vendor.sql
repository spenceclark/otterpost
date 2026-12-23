-- Run only inside cutover.sql, after exporting and checking application records.
SET LOCAL search_path=otterpost;
ALTER TABLE accounts DROP CONSTRAINT accounts_role_check,
 ADD CHECK (role IN ('customer','operator','service')),
 ADD COLUMN permissions text[] NOT NULL DEFAULT '{}',
 ADD COLUMN suspended boolean NOT NULL DEFAULT false;
ALTER TABLE web_sessions RENAME TO access_tokens;
DELETE FROM access_tokens;
ALTER TABLE web_requests RENAME TO operations;
ALTER TABLE operations DROP CONSTRAINT demo_commands_pkey;
CREATE UNIQUE INDEX actor_request ON operations(workspace_id,actor_id,request_id) NULLS NOT DISTINCT;
ALTER TABLE cases DROP CONSTRAINT cases_owner_check, DROP COLUMN automation_failed;
ALTER TABLE cases RENAME COLUMN request_event TO consent_id;
ALTER TABLE workspaces DROP COLUMN paused;
ALTER TABLE commitments RENAME COLUMN trace_id TO operation_id;
UPDATE commitments f SET operation_id=(SELECT r.receipt_id FROM operations r
 WHERE r.workspace_id=f.workspace_id AND r.case_id=f.case_id AND r.action='schedule'
 ORDER BY received_at DESC LIMIT 1);
ALTER TABLE timeline DROP COLUMN trace_id;
ALTER TABLE timeline RENAME COLUMN batch_id TO origin_id;
ALTER TABLE sms_outbox RENAME COLUMN batch_id TO operation_id;
ALTER TABLE sms_outbox RENAME COLUMN origin_batch_id TO origin_id;
ALTER TABLE tasks RENAME COLUMN interrupt_id TO external_reference;
UPDATE tasks SET external_reference=NULL;
DROP TABLE decision_feedback;
-- Remove exported private comments and their old stream references. Gaps cause a snapshot.
DELETE FROM timeline t USING operations o WHERE t.workspace_id=o.workspace_id
 AND t.receipt_id=o.receipt_id AND o.action='feedback';
DELETE FROM events WHERE event_type='operator.feedback';
UPDATE events SET payload=payload-'interrupt_id'-'trace_id';
CREATE TABLE subscriptions (
 id uuid PRIMARY KEY, workspace_id uuid NOT NULL, principal uuid NOT NULL,
 endpoint text NOT NULL, signing_key text NOT NULL CHECK(length(signing_key)>=32),
 excluded text[] NOT NULL DEFAULT '{}',
 FOREIGN KEY(workspace_id,principal) REFERENCES accounts ON DELETE CASCADE
);
CREATE TABLE deliveries (
 subscriber uuid REFERENCES subscriptions ON DELETE CASCADE,
 event_id uuid REFERENCES events ON DELETE CASCADE,
 attempts int NOT NULL DEFAULT 0, retry_at timestamptz NOT NULL DEFAULT now(),
 acknowledged_at timestamptz, PRIMARY KEY(subscriber,event_id)
);
CREATE INDEX pending_deliveries ON deliveries(retry_at) WHERE acknowledged_at IS NULL;
CREATE TABLE notes (
 id uuid PRIMARY KEY, workspace_id uuid NOT NULL, case_id uuid NOT NULL,
 author uuid NOT NULL, subject uuid NOT NULL, scope text NOT NULL CHECK(scope IN ('case','delivery','customer')),
 visibility text NOT NULL CHECK(visibility IN ('internal','staff')),
 body text NOT NULL, verified boolean NOT NULL, evidence_id uuid,
 created_at timestamptz NOT NULL, expires_at timestamptz, supersedes uuid UNIQUE REFERENCES notes,
 FOREIGN KEY(workspace_id,case_id) REFERENCES cases ON DELETE CASCADE,
 FOREIGN KEY(workspace_id,author) REFERENCES accounts
);
INSERT INTO migrations(version) VALUES(12);
