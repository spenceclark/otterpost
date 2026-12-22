SET LOCAL search_path = otterpost;

-- Only the consent endpoint can generate a scheduling request. Chat messages
-- and timer occurrences remain distinct so batches cannot combine the three.
ALTER TABLE inbox DROP CONSTRAINT valid_wakeup;
ALTER TABLE inbox ADD CONSTRAINT valid_wakeup CHECK (
    (event_type IN ('customer.message','customer.followup_requested')
       AND actor_id IS NOT NULL AND commitment_id IS NULL)
 OR (event_type = 'followup.due' AND source = 'scheduler' AND actor_id IS NULL
       AND commitment_id IS NOT NULL AND generation IS NOT NULL)
);

ALTER TABLE runs ADD COLUMN execution jsonb;
ALTER TABLE commitments ADD COLUMN evidence_id uuid;
ALTER TABLE commitments ADD COLUMN reason text;
