\set ON_ERROR_STOP on
\set hosted true
-- Dedicated staging database. The administrator provisions the five login
-- roles separately, with unique credentials. Never create local passwords here.
SELECT pg_advisory_lock(1050);
DO $$
BEGIN
 IF (SELECT count(*) FROM pg_roles WHERE rolname IN
    ('otterpost_app','otterpost_partner','portal_app','otto_setup','otto_app')
    AND rolcanlogin AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb)) <> 5
 THEN RAISE EXCEPTION 'Provision restricted staging roles first'; END IF;
END $$;
SELECT to_regclass('otterpost.migrations') IS NULL AS install \gset
\if :install
\ir ../db/local.sql
\endif
-- Never adopt a local demo or silently rotate an existing staging login.
\getenv alex_hash ALEX_HASH
\getenv sam_hash SAM_HASH
\getenv dispatch_hash DISPATCH_HASH
SELECT (SELECT max(version) FROM otterpost.migrations) IN (11,12)
  AND count(*)=3 AND count(*) FILTER (WHERE
    (username='alex' AND password_hash=:'alex_hash') OR
    (username='sam' AND password_hash=:'sam_hash') OR
    (username='dispatch' AND password_hash=:'dispatch_hash'))=3 AS verified
FROM otterpost.accounts WHERE role <> 'service' \gset
\if :verified
\else
DO $$ BEGIN RAISE EXCEPTION 'Unexpected staging baseline or login hashes'; END $$;
\endif
\ir ../db/otto.sql
\ir ../db/cutover.sql
SELECT pg_advisory_unlock(1050);
