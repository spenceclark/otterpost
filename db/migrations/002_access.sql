SET LOCAL search_path = otterpost;

CREATE TABLE accounts (
    workspace_id uuid REFERENCES workspaces ON DELETE CASCADE,
    id uuid DEFAULT gen_random_uuid(),
    username text UNIQUE NOT NULL,
    password_hash text NOT NULL,
    display_name text NOT NULL,
    role text NOT NULL CHECK (role IN ('customer', 'operator')),
    PRIMARY KEY (workspace_id, id)
);

CREATE TABLE web_sessions (
    token_hash bytea PRIMARY KEY,
    workspace_id uuid NOT NULL,
    account_id uuid NOT NULL,
    expires_at timestamptz NOT NULL,
    FOREIGN KEY (workspace_id, account_id) REFERENCES accounts ON DELETE CASCADE
);

ALTER TABLE cases ADD COLUMN control_version bigint NOT NULL DEFAULT 1;
ALTER TABLE cases ADD COLUMN owner text NOT NULL DEFAULT 'otto'
    CHECK (owner IN ('otto', 'operator'));

-- Preserve the existing simulator command history on upgrades.
ALTER TABLE demo_commands RENAME TO web_requests;
ALTER TABLE web_requests ADD COLUMN actor_id uuid;
ALTER TABLE web_requests ADD COLUMN receipt_id uuid NOT NULL DEFAULT gen_random_uuid();
ALTER TABLE web_requests ADD COLUMN content_hash bytea;
ALTER TABLE web_requests ADD UNIQUE (workspace_id, receipt_id);
ALTER TABLE web_requests ADD FOREIGN KEY (workspace_id, actor_id) REFERENCES accounts;
ALTER TABLE timeline ADD COLUMN receipt_id uuid;
ALTER TABLE timeline ADD FOREIGN KEY (workspace_id, receipt_id)
    REFERENCES web_requests (workspace_id, receipt_id);

-- Only shared customer messages enter the inbox. Private notes stay in the timeline.
CREATE TABLE inbox (
    workspace_id uuid,
    id uuid,
    case_id uuid NOT NULL,
    source text NOT NULL,
    external_id uuid NOT NULL,
    event_type text NOT NULL,
    actor_id uuid NOT NULL,
    sequence bigint NOT NULL,
    occurred_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL DEFAULT now(),
    payload_version integer NOT NULL,
    payload jsonb NOT NULL,
    status text NOT NULL DEFAULT 'pending',
    PRIMARY KEY (workspace_id, id),
    UNIQUE (workspace_id, source, external_id),
    UNIQUE (workspace_id, case_id, sequence),
    FOREIGN KEY (workspace_id, case_id) REFERENCES cases ON DELETE CASCADE,
    FOREIGN KEY (workspace_id, actor_id) REFERENCES accounts
);
