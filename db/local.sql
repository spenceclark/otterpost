-- Compose bootstrap. Run as the database owner, never the application role.
\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(1047);
SELECT NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'otterpost_app') AS needs_role \gset
\if :needs_role
    CREATE ROLE otterpost_app LOGIN PASSWORD 'local-demo';
\endif
CREATE SCHEMA IF NOT EXISTS otterpost;
CREATE SCHEMA IF NOT EXISTS checkpoints;
CREATE TABLE IF NOT EXISTS otterpost.migrations (
    version integer PRIMARY KEY, installed_at timestamptz DEFAULT now()
);
SELECT NOT EXISTS (SELECT FROM otterpost.migrations WHERE version = 1) AS apply_first \gset
\if :apply_first
    \ir migrations/001_promise.sql
    INSERT INTO otterpost.migrations(version) VALUES (1);
\endif
SELECT NOT EXISTS (SELECT FROM otterpost.migrations WHERE version = 2) AS apply_access \gset
\if :apply_access
    \ir migrations/002_access.sql
    INSERT INTO otterpost.migrations(version) VALUES (2);
\endif
SELECT NOT EXISTS (SELECT FROM otterpost.migrations WHERE version = 3) AS apply_processing \gset
\if :apply_processing
    \ir migrations/003_processing.sql
    INSERT INTO otterpost.migrations(version) VALUES (3);
\endif
SELECT NOT EXISTS (SELECT FROM otterpost.migrations WHERE version = 4) AS apply_decisions \gset
\if :apply_decisions
    \ir migrations/004_decisions.sql
    INSERT INTO otterpost.migrations(version) VALUES (4);
\endif
SELECT NOT EXISTS (SELECT FROM otterpost.migrations WHERE version = 5) AS apply_inference \gset
\if :apply_inference
    \ir migrations/005_inference.sql
    INSERT INTO otterpost.migrations(version) VALUES (5);
\endif
SELECT NOT EXISTS (SELECT FROM otterpost.migrations WHERE version = 6) AS apply_desk \gset
\if :apply_desk
    \ir migrations/006_desk.sql
    INSERT INTO otterpost.migrations(version) VALUES (6);
\endif
SELECT NOT EXISTS (SELECT FROM otterpost.migrations WHERE version = 7) AS apply_tracking \gset
\if :apply_tracking
    \ir migrations/007_tracking.sql
    INSERT INTO otterpost.migrations(version) VALUES (7);
\endif
SELECT NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'otterpost_partner') AS needs_partner \gset
\if :needs_partner
    CREATE ROLE otterpost_partner LOGIN PASSWORD 'local-fixture';
\endif
SELECT NOT EXISTS (SELECT FROM pg_roles WHERE rolname='otto_app') AS needs_otto \gset
\if :needs_otto
    CREATE ROLE otto_app LOGIN PASSWORD 'local-otto';
\endif
SELECT NOT EXISTS (SELECT FROM otterpost.migrations WHERE version=8) AS split \gset
\if :split
    \ir migrations/008_platform.sql
    INSERT INTO otterpost.migrations(version) VALUES (8);
\endif
SELECT NOT EXISTS (SELECT FROM otterpost.migrations WHERE version=9) AS dispatch \gset
\if :dispatch
    \ir migrations/009_dispatch.sql
    INSERT INTO otterpost.migrations(version) VALUES (9);
\endif
SELECT NOT EXISTS (SELECT FROM otterpost.migrations WHERE version=10) AS outbound \gset
\if :outbound
    \ir migrations/010_sms.sql
    INSERT INTO otterpost.migrations(version) VALUES (10);
\endif
SELECT NOT EXISTS (SELECT FROM otterpost.migrations WHERE version=11) AS inbound \gset
\if :inbound
    \ir migrations/011_inbound.sql
    INSERT INTO otterpost.migrations(version) VALUES (11);
\endif
-- The checkpointer's Python setup job needs DDL on checkpoints only.
SELECT NOT EXISTS (SELECT FROM pg_roles WHERE rolname='otto_setup') AS needs_setup \gset
\if :needs_setup
    CREATE ROLE otto_setup LOGIN PASSWORD 'local-checkpoints';
\endif
ALTER SCHEMA checkpoints OWNER TO otto_setup;
SELECT format('ALTER TABLE checkpoints.%I OWNER TO otto_setup',tablename)
FROM pg_tables WHERE schemaname='checkpoints' AND tableowner<>'otto_setup' \gexec
ALTER ROLE otto_setup SET search_path=checkpoints;
ALTER ROLE otterpost_app SET search_path=otterpost;
ALTER ROLE otterpost_partner SET search_path=otterpost;
GRANT SELECT, INSERT ON otterpost.courier_receipts TO otterpost_partner;
GRANT USAGE ON SCHEMA otterpost TO otterpost_partner;
GRANT SELECT ON otterpost.partner_feed TO otterpost_partner;
GRANT USAGE ON SCHEMA otterpost TO otterpost_app;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA otterpost TO otterpost_app;
REVOKE ALL ON otterpost.courier_receipts FROM otterpost_app;
REVOKE INSERT, UPDATE ON otterpost.migrations, otterpost.accounts FROM otterpost_app;
GRANT DELETE ON otterpost.web_sessions TO otterpost_app;
\ir seed.sql
\getenv enabled OTTO_ENABLED
\if :enabled
\else
    UPDATE otterpost.cases SET owner='operator',assignment=assignment+1,control_version=control_version+1
    WHERE owner='otto' AND resolved_at IS NULL;
\endif
COMMIT;
