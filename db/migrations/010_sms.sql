SET LOCAL search_path = otterpost;

-- A consent from the simulator or a previous phone enrolment cannot be
-- repurposed for a new recipient. Existing v9 rows were simulation only.
ALTER TABLE cases ADD COLUMN sms_enrollment text NOT NULL DEFAULT 'simulated';

-- Keep the original per-generation key. The random notification ID allows
-- a signed callback to find its operation even if the POST response was lost.
ALTER TABLE sms_outbox
    DROP CONSTRAINT sms_outbox_status_check,
    DROP CONSTRAINT sms_outbox_check,
    ADD COLUMN channel text NOT NULL DEFAULT 'simulated' CHECK (channel IN ('simulated','twilio')),
    ADD COLUMN notification_id uuid NOT NULL DEFAULT gen_random_uuid() UNIQUE,
    ADD COLUMN provider_sid text UNIQUE,
    ADD CHECK (status IN ('pending','suppressed','uncertain','queued','sent','delivered','failed')),
    ADD CHECK ((channel='simulated' AND status='sent') = (simulated_receipt IS NOT NULL)),
    ADD CHECK (channel='twilio' OR (provider_sid IS NULL AND status IN ('pending','sent','suppressed')));

CREATE TABLE sms_status_events (
    notification_id uuid REFERENCES sms_outbox(notification_id) ON DELETE CASCADE,
    status text,
    received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (notification_id,status)
);

-- Keep the one-use arm and spend even if a fixture reset removes the outbox.
-- There is deliberately no cascading FK. A timeout counts against the limit.
CREATE TABLE sms_segment_spend (
    arm_id uuid PRIMARY KEY,
    notification_id uuid NOT NULL UNIQUE,
    billing_day date NOT NULL,
    segments integer NOT NULL CHECK (segments > 0),
    reserved_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX sms_spend_day ON sms_segment_spend(billing_day);
