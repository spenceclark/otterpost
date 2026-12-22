SET LOCAL search_path = otterpost;

ALTER TABLE cases ADD COLUMN lease_generation bigint NOT NULL DEFAULT 0;
ALTER TABLE cases ADD COLUMN lease_until timestamptz;

CREATE TABLE case_sessions (
    workspace_id uuid,
    case_id uuid,
    thread_id uuid NOT NULL DEFAULT gen_random_uuid(),
    generation bigint NOT NULL,
    retired_at timestamptz,
    PRIMARY KEY (workspace_id, case_id, generation),
    UNIQUE (workspace_id, case_id, thread_id),
    FOREIGN KEY (workspace_id, case_id) REFERENCES cases ON DELETE CASCADE
);
CREATE UNIQUE INDEX active_session ON case_sessions (workspace_id, case_id)
    WHERE retired_at IS NULL;

CREATE TABLE batches (
    workspace_id uuid,
    case_id uuid,
    id uuid DEFAULT gen_random_uuid(),
    status text NOT NULL CHECK (status IN ('running','retry','committed','failed','superseded')),
    retry_at timestamptz,
    failures integer NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, case_id, id),
    FOREIGN KEY (workspace_id, case_id) REFERENCES cases ON DELETE CASCADE
);
CREATE UNIQUE INDEX active_batch ON batches (workspace_id, case_id)
    WHERE status IN ('running','retry');

CREATE TABLE runs (
    workspace_id uuid,
    case_id uuid,
    batch_id uuid NOT NULL,
    lease_generation bigint,
    thread_id uuid NOT NULL,
    input_version bigint NOT NULL,
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    finished_at timestamptz,
    outcome text NOT NULL CHECK (outcome IN
        ('running','committed','expired','stale','retry','failed','superseded')),
    PRIMARY KEY (workspace_id, case_id, lease_generation),
    FOREIGN KEY (workspace_id, case_id, batch_id) REFERENCES batches ON DELETE CASCADE,
    FOREIGN KEY (workspace_id, case_id, thread_id)
        REFERENCES case_sessions (workspace_id, case_id, thread_id) ON DELETE CASCADE
);

ALTER TABLE inbox ALTER COLUMN actor_id DROP NOT NULL;
ALTER TABLE inbox ADD COLUMN batch_id uuid;
ALTER TABLE inbox ADD FOREIGN KEY (workspace_id, case_id, batch_id)
    REFERENCES batches ON DELETE CASCADE;
ALTER TABLE inbox ADD COLUMN commitment_id uuid;
ALTER TABLE inbox ADD COLUMN generation bigint;
ALTER TABLE inbox ADD CONSTRAINT inbox_state CHECK
    (status IN ('pending','claimed','processed','failed','superseded'));
ALTER TABLE inbox ADD CONSTRAINT valid_wakeup CHECK (
    (event_type = 'customer.message' AND actor_id IS NOT NULL AND commitment_id IS NULL)
 OR (event_type = 'followup.due' AND source = 'scheduler' AND actor_id IS NULL
     AND commitment_id IS NOT NULL AND generation IS NOT NULL)
);
CREATE INDEX inbox_ready ON inbox (workspace_id, case_id, sequence)
    WHERE status IN ('pending','claimed');
CREATE UNIQUE INDEX one_timer_occurrence ON inbox (workspace_id, commitment_id, generation)
    WHERE event_type = 'followup.due';

ALTER TABLE timeline ADD COLUMN batch_id uuid;
ALTER TABLE timeline ADD FOREIGN KEY (workspace_id, case_id, batch_id)
    REFERENCES batches ON DELETE CASCADE;
CREATE UNIQUE INDEX one_batch_reply ON timeline (workspace_id, case_id, batch_id)
    WHERE audience = 'shared' AND batch_id IS NOT NULL;

ALTER TABLE commitments ADD COLUMN generation bigint NOT NULL DEFAULT 1;
ALTER TABLE sms_outbox ADD COLUMN generation bigint NOT NULL DEFAULT 1;
ALTER TABLE sms_outbox DROP CONSTRAINT sms_outbox_pkey;
ALTER TABLE sms_outbox ADD PRIMARY KEY (workspace_id, commitment_id, generation);
ALTER TABLE sms_outbox ADD COLUMN batch_id uuid;
-- Already queued v1/v2 texts have no producing batch. They can still dispatch.
CREATE INDEX due_commitments ON commitments (due_at) WHERE status = 'scheduled' AND fired_at IS NULL;
