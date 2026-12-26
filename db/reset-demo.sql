\set ON_ERROR_STOP on
BEGIN;
\ir settings.sql
TRUNCATE application.approvals;
DELETE FROM otto.private_checks WHERE workspace_id='10000000-0000-4000-8000-000000000001';
DELETE FROM otto.case_notes WHERE workspace_id='10000000-0000-4000-8000-000000000001';
DELETE FROM application.otto_cases WHERE workspace_id='10000000-0000-4000-8000-000000000001';
DELETE FROM application.customer_memory WHERE workspace_id='10000000-0000-4000-8000-000000000001';
DELETE FROM application.fact_evidence WHERE workspace_id='10000000-0000-4000-8000-000000000001';
DELETE FROM application.answers_read WHERE workspace_id='10000000-0000-4000-8000-000000000001';
DELETE FROM application.review_runs WHERE workspace_id='10000000-0000-4000-8000-000000000001';
DELETE FROM application.business_facts WHERE workspace_id='10000000-0000-4000-8000-000000000001';
DELETE FROM application.parcel_depots WHERE workspace_id='10000000-0000-4000-8000-000000000001';
-- Keep real opt-outs, spend and SIDs. A waiting reply belongs to the take that is ending.
UPDATE application.text_inbound SET body=NULL WHERE body IS NOT NULL;
TRUNCATE application.sessions, application.relay, application.commands, application.activity, application.ratings;
DELETE FROM otterpost.notes WHERE workspace_id='10000000-0000-4000-8000-000000000001';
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
-- Reset the local phone only. Retain real opt-outs, SID tombstones and
-- live spend across takes. Never route a pending reply to a reseeded case.
DELETE FROM otterpost.sms_inbound WHERE workspace_id='10000000-0000-4000-8000-000000000001' AND simulated;
DELETE FROM otterpost.sms_optouts WHERE workspace_id='10000000-0000-4000-8000-000000000001' AND simulated;
UPDATE otterpost.sms_inbound SET status='ignored',body=NULL
WHERE workspace_id='10000000-0000-4000-8000-000000000001' AND status='pending';
-- Retire case history before the accounts that authored it. Cascades include
-- rating receipts, disputes and escalations for this demo workspace only.
DELETE FROM otterpost.cases WHERE workspace_id = '10000000-0000-4000-8000-000000000001';
DELETE FROM otterpost.workspaces WHERE id = '10000000-0000-4000-8000-000000000001';
\ir seed.sql
\ir provision.sql
\ir depots.sql
\if :enabled
UPDATE cases SET owner=:'principal' WHERE workspace_id='10000000-0000-4000-8000-000000000001';
\endif
COMMIT;
