-- One-time transfer under the bootstrap lock, after stopping the v7 writers.
-- Retain the operational schema name and all opaque IDs. New FKs stay local.
SET LOCAL search_path = otterpost;
ALTER TABLE workspaces ADD COLUMN paused boolean NOT NULL DEFAULT false;
ALTER TABLE cases ADD COLUMN assignment bigint NOT NULL DEFAULT 1;
ALTER TABLE cases ADD COLUMN automation_failed boolean NOT NULL DEFAULT false;
ALTER TABLE cases ADD COLUMN request_event uuid;
ALTER TABLE cases ADD COLUMN assigned_at timestamptz;
ALTER TABLE timeline DROP CONSTRAINT timeline_workspace_id_case_id_batch_id_fkey;
ALTER TABLE timeline ADD COLUMN trace_id uuid;
UPDATE timeline t SET trace_id=(r.execution->>'trace_id')::uuid FROM runs r
WHERE (r.workspace_id,r.case_id,r.batch_id)=(t.workspace_id,t.case_id,t.batch_id)
AND r.outcome='committed';
ALTER TABLE web_requests ADD COLUMN result jsonb;
ALTER TABLE commitments ADD COLUMN trace_id uuid;
ALTER TABLE sms_outbox ADD COLUMN automated boolean NOT NULL DEFAULT true;
ALTER TABLE sms_outbox ADD COLUMN assignment bigint NOT NULL DEFAULT 1;
ALTER TABLE cases ALTER COLUMN owner SET DEFAULT 'operator';

CREATE TABLE events (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id uuid NOT NULL, case_id uuid NOT NULL, reference text NOT NULL,
    case_version bigint NOT NULL, assignment bigint NOT NULL,
    sequence bigint NOT NULL, event_type text NOT NULL,
    actor_kind text NOT NULL, actor_id uuid, causation_id uuid NOT NULL,
    occurred_at timestamptz NOT NULL, payload jsonb NOT NULL DEFAULT '{}',
    attempts integer NOT NULL DEFAULT 0, retry_at timestamptz NOT NULL DEFAULT now(),
    acknowledged_at timestamptz, handled boolean NOT NULL DEFAULT false,
    FOREIGN KEY (workspace_id,case_id) REFERENCES cases ON DELETE CASCADE
);
CREATE INDEX event_pending ON events(retry_at) WHERE acknowledged_at IS NULL;
CREATE TABLE tasks (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id uuid NOT NULL, case_id uuid NOT NULL, kind text NOT NULL,
    status text NOT NULL, assignee uuid, finding text, slot text,
    expires_at timestamptz NOT NULL, version bigint NOT NULL,
    decided_by uuid, interrupt_id text,
    FOREIGN KEY (workspace_id,case_id) REFERENCES cases ON DELETE CASCADE
);
CREATE UNIQUE INDEX pending_task ON tasks(workspace_id,case_id) WHERE status IN ('open','claimed','approved');
CREATE TABLE bookings (
    id uuid PRIMARY KEY, workspace_id uuid NOT NULL, case_id uuid NOT NULL,
    evidence_id uuid NOT NULL REFERENCES tasks ON DELETE CASCADE, slot text NOT NULL,
    approval_id uuid REFERENCES tasks, status text NOT NULL, automated boolean NOT NULL,
    assignment bigint NOT NULL, confirmation uuid, due_at timestamptz NOT NULL,
    UNIQUE(workspace_id,case_id,evidence_id),
    FOREIGN KEY (workspace_id,case_id) REFERENCES cases ON DELETE CASCADE
);
CREATE TABLE courier_receipts (
    id uuid PRIMARY KEY, confirmation uuid NOT NULL DEFAULT gen_random_uuid(), slot text NOT NULL
);

-- Pending v7 inputs already exist in the durable inbox. Mirror delivery state so
-- they remain visible to the desk, without publishing another copy.
INSERT INTO events(id,workspace_id,case_id,reference,case_version,assignment,sequence,event_type,
                   actor_kind,actor_id,causation_id,occurred_at,payload,acknowledged_at)
SELECT i.id,c.workspace_id,c.id,s.reference,c.control_version,c.assignment,i.sequence,i.event_type,
       CASE WHEN i.actor_id IS NULL THEN 'scheduler' ELSE 'customer' END,
       i.actor_id,i.external_id,i.occurred_at,i.payload,now()
FROM inbox i JOIN cases c ON (c.workspace_id,c.id)=(i.workspace_id,i.case_id)
JOIN shipments s ON (s.workspace_id,s.id)=(c.workspace_id,c.shipment_id)
WHERE i.status IN ('pending','claimed');
UPDATE cases c SET request_event=e.id FROM events e WHERE e.case_id=c.id
 AND e.workspace_id=c.workspace_id AND e.event_type='customer.followup_requested' AND c.sms_consent;

CREATE SCHEMA otto;
CREATE TABLE otto.lanes (
    workspace_id uuid, id uuid, reference text NOT NULL,
    lease_generation bigint NOT NULL DEFAULT 0, lease_until timestamptz,
    PRIMARY KEY(workspace_id,id)
);
INSERT INTO otto.lanes SELECT c.workspace_id,c.id,s.reference,c.lease_generation,NULL
 FROM cases c JOIN shipments s ON (s.workspace_id,s.id)=(c.workspace_id,c.shipment_id);
ALTER TABLE cases DROP COLUMN lease_generation, DROP COLUMN lease_until;
ALTER TABLE inbox DROP CONSTRAINT inbox_workspace_id_case_id_fkey,
 DROP CONSTRAINT inbox_workspace_id_actor_id_fkey, DROP CONSTRAINT valid_wakeup;
ALTER TABLE case_sessions DROP CONSTRAINT case_sessions_workspace_id_case_id_fkey;
ALTER TABLE batches DROP CONSTRAINT batches_workspace_id_case_id_fkey;
ALTER TABLE inbox SET SCHEMA otto;
ALTER TABLE case_sessions SET SCHEMA otto;
ALTER TABLE runs SET SCHEMA otto;
ALTER TABLE batches SET SCHEMA otto;
ALTER TABLE inference_calls SET SCHEMA otto;
ALTER FUNCTION review_at(date) SET SCHEMA otto;
ALTER FUNCTION review_day(timestamptz) SET SCHEMA otto;
REVOKE ALL ON ALL TABLES IN SCHEMA otto FROM otterpost_app;
REVOKE ALL ON SCHEMA checkpoints FROM otterpost_app;
REVOKE ALL ON ALL TABLES IN SCHEMA checkpoints FROM otterpost_app;
