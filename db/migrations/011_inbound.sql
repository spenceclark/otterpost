SET LOCAL search_path = otterpost;

-- Live STOP records and deduplication keys must outlive the synthetic fixture.
-- Neither table stores a phone number. The reset job drops simulated rows and
-- clears any pending message bodies before replacing the demo accounts.
CREATE TABLE sms_optouts (
    workspace_id uuid, customer_id uuid,
    simulated boolean NOT NULL,
    stopped_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (workspace_id, customer_id)
);

CREATE TABLE sms_inbound (
    workspace_id uuid, sid text,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    customer_id uuid NOT NULL,
    enrollment_id text NOT NULL,
    simulated boolean NOT NULL,
    received_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    status text NOT NULL CHECK (status IN ('ignored','stopped','pending','routed')),
    case_id uuid,
    body text,
    PRIMARY KEY (workspace_id, sid),
    CHECK ((status = 'pending') = (body IS NOT NULL)),
    CHECK ((status = 'routed') = (case_id IS NOT NULL))
);
CREATE INDEX pending_sms ON sms_inbound(workspace_id,customer_id,enrollment_id,received_at,id)
    WHERE status='pending';
