SET LOCAL search_path = otterpost;

-- Billing survives a demo reset. Retain opaque batch IDs for reconciliation,
-- without a cascading foreign key to disposable parcel data.
CREATE TABLE inference_calls (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    batch_id uuid NOT NULL,
    started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    billing_day date NOT NULL,
    reserved_usd numeric NOT NULL CHECK (reserved_usd > 0),
    cost_usd numeric CHECK (cost_usd >= 0),
    input_tokens integer CHECK (input_tokens >= 0),
    output_tokens integer CHECK (output_tokens >= 0),
    finished_at timestamptz
);
CREATE INDEX inference_day ON inference_calls (billing_day);
-- Freeze the original decision at queue time. A later opt-in can reuse the
-- commitment row with a new generation and a different evidence event.
ALTER TABLE sms_outbox ADD COLUMN origin_batch_id uuid;
