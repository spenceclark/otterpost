\set ON_ERROR_STOP on
BEGIN;
SELECT pg_advisory_xact_lock(1047);
\ir settings.sql
\ir application.sql
SET LOCAL search_path=otterpost;
SELECT max(version)=11 AS upgrading FROM migrations \gset
\if :upgrading
SELECT coalesce(bool_or(paused),false) AS suspended FROM workspaces \gset
CREATE TEMP TABLE before_split ON COMMIT DROP AS
 SELECT (SELECT count(*) FROM decision_feedback) ratings,
 (SELECT count(*) FROM timeline WHERE trace_id IS NOT NULL) traces,
 (SELECT count(*) FROM events WHERE acknowledged_at IS NULL) pending,
 (SELECT count(*) FROM commitments) promises,(SELECT count(*) FROM tasks) tasks,
 (SELECT count(*) FROM web_requests) operations,(SELECT count(*) FROM accounts) identities;
TABLE before_split;
INSERT INTO application.activity(workspace_id,case_id,sequence,receipt_id,trace_id,decision,source,body,occurred_at,failed)
SELECT t.workspace_id,t.case_id,t.sequence,t.receipt_id,t.trace_id,
 coalesce(r.actor_id IS NULL AND t.source='Otto' AND r.action IN ('reply','schedule','send','review','assist','book','premium'),false),
 t.source,CASE WHEN r.action='feedback' THEN t.body END,t.occurred_at, false
FROM timeline t LEFT JOIN web_requests r USING(workspace_id,case_id,receipt_id)
WHERE t.trace_id IS NOT NULL OR r.action='feedback' OR (t.source='Otto' AND r.actor_id IS NULL);
INSERT INTO application.ratings
SELECT f.workspace_id,f.case_id,f.decision_sequence,r.actor_id,r.request_id,f.receipt_id,f.rating,t.body,r.result
FROM decision_feedback f JOIN web_requests r USING(workspace_id,case_id,receipt_id)
 JOIN timeline t USING(workspace_id,case_id,receipt_id);
INSERT INTO application.commands(workspace_id,case_id,request_id,upstream_id,command,receipt,trace_id,reference,assignment)
 SELECT b.workspace_id,b.case_id,r.request_id,r.request_id,b.command,coalesce(b.receipt,r.result),(b.command->>'trace_id')::uuid,s.reference,c.assignment
 FROM otto.batches b JOIN cases c ON (b.workspace_id,b.case_id)=(c.workspace_id,c.id) JOIN shipments s ON s.workspace_id=c.workspace_id AND s.id=c.shipment_id JOIN web_requests r ON r.workspace_id=b.workspace_id AND r.case_id=b.case_id AND r.request_id=(b.command->>'request_id')::uuid
 WHERE b.command IS NOT NULL;
INSERT INTO application.approvals SELECT workspace_id,case_id,id,interrupt_id FROM tasks WHERE interrupt_id IS NOT NULL;
-- Retain pending approval correlations, provider receipts and feedback outside operations.
INSERT INTO application.relay(id,case_id,envelope,handled)
SELECT id,case_id,(to_jsonb(e)-ARRAY['id','handled','attempts','retry_at','acknowledged_at'])
 ||jsonb_build_object('event_id',id,'source','platform','schema_version',1,'correlation_id',case_id),handled
FROM events e WHERE acknowledged_at IS NULL;
UPDATE otto.lanes SET lease_until=NULL,lease_generation=lease_generation+1;
-- Preserve a missing proposal/receipt correlation even for a completed v11 batch
-- whose local journal has already been retired.
INSERT INTO application.commands(workspace_id,case_id,request_id,upstream_id,command,receipt,trace_id,reference,assignment)
SELECT o.workspace_id,o.case_id,o.request_id,o.request_id,
 jsonb_build_object('action',o.action,'request_id',o.request_id,'expected_version',c.control_version),
 o.result,t.trace_id,s.reference,c.assignment
FROM web_requests o JOIN timeline t USING(workspace_id,case_id,receipt_id)
JOIN cases c ON c.workspace_id=o.workspace_id AND c.id=o.case_id
JOIN shipments s ON s.workspace_id=c.workspace_id AND s.id=c.shipment_id
WHERE o.actor_id IS NULL AND o.action='schedule' AND t.trace_id IS NOT NULL
ON CONFLICT DO NOTHING;
DO $$ BEGIN
 IF EXISTS(SELECT FROM before_split WHERE ratings<>(SELECT count(*) FROM application.ratings)
 OR traces<>(SELECT count(*) FROM application.activity WHERE trace_id IS NOT NULL)
 OR pending<>(SELECT count(*) FROM application.relay)) THEN RAISE EXCEPTION 'Export mismatch'; END IF;
END $$;
\ir migrations/012_vendor.sql
\ir provision.sql
UPDATE cases SET owner=:'principal' WHERE owner='otto';
-- Only assign a freshly created demonstration workspace. Never reclaim existing work.
\if :{?fresh}
\if :fresh
\if :enabled
UPDATE cases SET owner=:'principal' WHERE workspace_id=:'workspace';
\endif
\endif
\endif
UPDATE operations SET actor_id=:'principal' WHERE actor_id IS NULL;
INSERT INTO deliveries SELECT :'principal',id,attempts,retry_at,acknowledged_at FROM events;
ALTER TABLE events DROP COLUMN attempts,DROP COLUMN retry_at,DROP COLUMN acknowledged_at,DROP COLUMN handled;
DO $$ BEGIN
 IF EXISTS(SELECT FROM before_split WHERE promises<>(SELECT count(*) FROM commitments)
 OR tasks<>(SELECT count(*) FROM tasks) OR operations<>(SELECT count(*) FROM operations)
 OR identities+1<>(SELECT count(*) FROM accounts))
 OR EXISTS(SELECT FROM application.ratings r LEFT JOIN application.activity a
 ON (r.workspace_id,r.case_id,r.decision_sequence)=(a.workspace_id,a.case_id,a.sequence)
 WHERE a.decision IS NOT TRUE) THEN RAISE EXCEPTION 'Cutover mismatch'; END IF;
END $$;
GRANT SELECT,INSERT,UPDATE ON notes,deliveries TO otterpost_app;
GRANT SELECT ON subscriptions TO otterpost_app;
GRANT UPDATE(suspended) ON accounts TO otterpost_app;
\else
\ir provision.sql
\endif
\ir depots.sql
\if :{?dry_run}
ROLLBACK;
\else
COMMIT;
\endif
