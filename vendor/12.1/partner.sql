-- Only the courier can attest to a closed operation. The vendor has no SQL access.
\set ON_ERROR_STOP on
BEGIN;
CREATE SCHEMA IF NOT EXISTS courier;
CREATE TABLE IF NOT EXISTS courier.closed_operations (
    id uuid PRIMARY KEY, closed_at timestamptz NOT NULL DEFAULT now()
);
GRANT USAGE ON SCHEMA courier TO otterpost_partner;
GRANT SELECT, INSERT ON courier.closed_operations TO otterpost_partner;
COMMIT;
