SET LOCAL search_path = otterpost;

-- Reopen the investigation without rewriting the shipment's delivery evidence.
-- An original delivery can predate this migration. Only an explicit resolution
-- after a dispute should produce a dispute resolution timestamp.
ALTER TABLE cases ADD COLUMN dispute_open boolean NOT NULL DEFAULT false,
    ADD COLUMN dispute_resolved_at timestamptz,
    ADD CHECK (NOT dispute_open OR (owner='operator' AND resolved_at IS NULL
                                   AND dispute_resolved_at IS NULL AND NOT sms_consent)),
    ADD CHECK (dispute_resolved_at IS NULL OR resolved_at IS NOT NULL);

ALTER TABLE tasks ADD COLUMN escalated_at timestamptz,
    ADD CHECK (escalated_at IS NULL OR (kind='access' AND escalated_at>=expires_at));
CREATE INDEX pending_escalation ON tasks(workspace_id,expires_at)
    WHERE kind='access' AND status IN ('open','claimed') AND escalated_at IS NULL;

-- A decision has at most one rating. The feedback receipt identifies the staff
-- request and its private timeline entry. No copy of the comment goes to Otto.
CREATE TABLE decision_feedback (
    workspace_id uuid, case_id uuid, decision_sequence bigint,
    rating text NOT NULL CHECK (rating IN ('helpful','needs_review')),
    receipt_id uuid NOT NULL,
    PRIMARY KEY (workspace_id,case_id,decision_sequence),
    UNIQUE (workspace_id,receipt_id),
    FOREIGN KEY (workspace_id,case_id,decision_sequence) REFERENCES timeline ON DELETE CASCADE,
    FOREIGN KEY (workspace_id,receipt_id) REFERENCES web_requests(workspace_id,receipt_id) ON DELETE CASCADE
);
