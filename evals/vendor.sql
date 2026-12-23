\set ON_ERROR_STOP on
\ir /db/vendor/install.sql
BEGIN;
SET LOCAL search_path=otterpost;
\set workspace '10000000-0000-4000-8000-000000000001'
\set principal '50000000-0000-4000-8000-000000000002'
\set username depot
\set display 'Depot desk'
\set permissions '{read,assist,notes}'
\set suspended false
\set access 'local-limited-service'
\set subscriber :principal
\set signing 'local-subscription-synthetic-only-000'
\set excluded '{}'
\set endpoint 'http://subscriber:9000/events'
\ir /db/vendor/service.sql
DO $$ BEGIN
IF to_regnamespace('otto') IS NOT NULL OR to_regnamespace('application') IS NOT NULL
THEN RAISE EXCEPTION 'Use a vendor-only database'; END IF;
END $$;
COMMIT;
