\set ON_ERROR_STOP on
BEGIN;
SELECT to_regnamespace('otterpost') IS NULL AS fresh \gset
\if :fresh
CREATE ROLE otterpost_app LOGIN PASSWORD 'local-demo';
CREATE ROLE otterpost_partner LOGIN PASSWORD 'local-fixture';
\ir schema.sql
INSERT INTO otterpost.migrations(version) VALUES(12);
ALTER ROLE otterpost_app SET search_path=otterpost;
ALTER ROLE otterpost_partner SET search_path=otterpost;
GRANT USAGE ON SCHEMA otterpost TO otterpost_app,otterpost_partner;
GRANT SELECT,INSERT,UPDATE ON ALL TABLES IN SCHEMA otterpost TO otterpost_app;
REVOKE ALL ON otterpost.courier_receipts FROM otterpost_app;
REVOKE INSERT,UPDATE ON otterpost.accounts,otterpost.migrations,otterpost.subscriptions FROM otterpost_app;
GRANT UPDATE(suspended) ON otterpost.accounts TO otterpost_app;
GRANT DELETE ON otterpost.access_tokens TO otterpost_app;
GRANT SELECT,INSERT ON otterpost.courier_receipts TO otterpost_partner;
GRANT SELECT ON otterpost.partner_feed TO otterpost_partner;
\ir fixture.sql
\endif
COMMIT;
