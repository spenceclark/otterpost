\set ON_ERROR_STOP on
BEGIN;
-- Match only this demo's opaque thread IDs, leaving other workspaces alone.
CREATE TEMP TABLE demo_threads ON COMMIT DROP AS SELECT thread_id::text AS thread_id
FROM otto.case_sessions WHERE workspace_id = '10000000-0000-4000-8000-000000000001';
INSERT INTO demo_threads SELECT split_part(command->>'interrupt_id',':',1) FROM otto.batches
WHERE workspace_id='10000000-0000-4000-8000-000000000001' AND command->>'interrupt_id' IS NOT NULL;
SELECT to_regclass('checkpoints.checkpoints') IS NOT NULL AS has_saver \gset
\if :has_saver
DELETE FROM checkpoints.checkpoint_writes WHERE thread_id IN (SELECT thread_id FROM demo_threads);
DELETE FROM checkpoints.checkpoint_blobs WHERE thread_id IN (SELECT thread_id FROM demo_threads);
DELETE FROM checkpoints.checkpoints WHERE thread_id IN (SELECT thread_id FROM demo_threads);
\endif
DELETE FROM otto.inbox WHERE workspace_id='10000000-0000-4000-8000-000000000001';
DELETE FROM otto.batches WHERE workspace_id='10000000-0000-4000-8000-000000000001';
DELETE FROM otto.case_sessions WHERE workspace_id='10000000-0000-4000-8000-000000000001';
DELETE FROM otto.lanes WHERE workspace_id='10000000-0000-4000-8000-000000000001';
DELETE FROM otterpost.courier_receipts WHERE id IN (SELECT id FROM otterpost.bookings WHERE workspace_id='10000000-0000-4000-8000-000000000001');
-- Retire case history before the accounts that authored it. Cascades include
-- rating receipts, disputes and escalations for this demo workspace only.
DELETE FROM otterpost.cases WHERE workspace_id = '10000000-0000-4000-8000-000000000001';
DELETE FROM otterpost.workspaces WHERE id = '10000000-0000-4000-8000-000000000001';
\ir seed.sql
COMMIT;
