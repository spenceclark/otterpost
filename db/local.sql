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
GRANT USAGE ON SCHEMA otterpost TO otterpost_partner;
GRANT SELECT ON otterpost.partner_feed TO otterpost_partner;
GRANT USAGE ON SCHEMA otterpost TO otterpost_app;
GRANT SELECT, INSERT, UPDATE ON ALL TABLES IN SCHEMA otterpost TO otterpost_app;
REVOKE INSERT, UPDATE ON otterpost.migrations, otterpost.accounts FROM otterpost_app;
GRANT DELETE ON otterpost.web_sessions TO otterpost_app;
\ir seed.sql
COMMIT;
