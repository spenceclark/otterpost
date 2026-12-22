SET LOCAL search_path = otterpost;

CREATE TABLE workspaces (
    id uuid PRIMARY KEY,
    clock_at timestamptz NOT NULL
);

CREATE TABLE shipments (
    workspace_id uuid REFERENCES workspaces ON DELETE CASCADE,
    id uuid DEFAULT gen_random_uuid(),
    customer_id uuid NOT NULL,
    reference text NOT NULL,
    eta timestamptz NOT NULL,
    delivered_at timestamptz,
    PRIMARY KEY (workspace_id, id),
    UNIQUE (workspace_id, reference)
);

CREATE TABLE cases (
    workspace_id uuid,
    id uuid DEFAULT gen_random_uuid(),
    shipment_id uuid NOT NULL,
    issue text NOT NULL,
    resolved_at timestamptz,
    sms_consent boolean NOT NULL DEFAULT false,
    last_sequence bigint NOT NULL DEFAULT 0,
    PRIMARY KEY (workspace_id, id),
    FOREIGN KEY (workspace_id, shipment_id) REFERENCES shipments ON DELETE CASCADE
);
CREATE UNIQUE INDEX open_issue ON cases(workspace_id, shipment_id, issue)
    WHERE resolved_at IS NULL;

CREATE TABLE demo_commands (
    workspace_id uuid,
    case_id uuid,
    request_id uuid,
    action text NOT NULL,
    received_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id, request_id),
    FOREIGN KEY (workspace_id, case_id) REFERENCES cases ON DELETE CASCADE
);

CREATE TABLE commitments (
    workspace_id uuid,
    case_id uuid,
    id uuid DEFAULT gen_random_uuid(),
    due_at timestamptz NOT NULL,
    purpose text NOT NULL CHECK (purpose = 'delay_sms'),
    status text NOT NULL CHECK (status IN ('scheduled','queued','sent','cancelled')),
    fired_at timestamptz,
    PRIMARY KEY (workspace_id, id),
    FOREIGN KEY (workspace_id, case_id) REFERENCES cases ON DELETE CASCADE,
    UNIQUE (workspace_id, case_id, purpose)
);

-- One command per one-shot commitment. Only the local adapter can record a
-- receipt atomically in this database. External sends need reconciliation.
CREATE TABLE sms_outbox (
    workspace_id uuid,
    commitment_id uuid,
    body text NOT NULL,
    status text NOT NULL CHECK (status IN ('pending','sent','suppressed')),
    simulated_receipt uuid UNIQUE,
    PRIMARY KEY (workspace_id, commitment_id),
    FOREIGN KEY (workspace_id, commitment_id) REFERENCES commitments ON DELETE CASCADE,
    CHECK ((status = 'sent') = (simulated_receipt IS NOT NULL))
);

CREATE TABLE timeline (
    workspace_id uuid,
    case_id uuid,
    sequence bigint,
    occurred_at timestamptz NOT NULL,
    source text NOT NULL,
    audience text NOT NULL CHECK (audience IN ('shared','dispatch')),
    body text NOT NULL,
    PRIMARY KEY (workspace_id, case_id, sequence),
    FOREIGN KEY (workspace_id, case_id) REFERENCES cases ON DELETE CASCADE
);
