\set ON_ERROR_STOP on
BEGIN;
-- Match only this demo's opaque thread IDs, leaving other workspaces alone.
CREATE TEMP TABLE demo_threads ON COMMIT DROP AS SELECT thread_id::text AS thread_id
FROM otterpost.case_sessions WHERE workspace_id = '10000000-0000-4000-8000-000000000001';
DELETE FROM checkpoints.checkpoint_writes WHERE thread_id IN (SELECT thread_id FROM demo_threads);
DELETE FROM checkpoints.checkpoint_blobs WHERE thread_id IN (SELECT thread_id FROM demo_threads);
DELETE FROM checkpoints.checkpoints WHERE thread_id IN (SELECT thread_id FROM demo_threads);
-- Retire case history before the accounts that authored it.
DELETE FROM otterpost.cases WHERE workspace_id = '10000000-0000-4000-8000-000000000001';
DELETE FROM otterpost.workspaces WHERE id = '10000000-0000-4000-8000-000000000001';
\ir seed.sql
COMMIT;
