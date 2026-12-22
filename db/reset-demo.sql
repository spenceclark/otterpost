\set ON_ERROR_STOP on
BEGIN;
-- Retire case history before the accounts that authored it.
DELETE FROM otterpost.cases WHERE workspace_id = '10000000-0000-4000-8000-000000000001';
DELETE FROM otterpost.workspaces WHERE id = '10000000-0000-4000-8000-000000000001';
\ir seed.sql
COMMIT;
