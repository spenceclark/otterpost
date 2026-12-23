-- Empty disposable project only. Simulate stopped writers with a populated schema 11.
\set ON_ERROR_STOP on
DO $$ BEGIN IF to_regnamespace('otterpost') IS NOT NULL THEN RAISE EXCEPTION 'Use an empty database'; END IF; END $$;
\ir local.sql
\ir otto.sql
BEGIN;
SET LOCAL search_path=otterpost;
SELECT workspace_id AS w,id AS c FROM cases WHERE id='30000000-0000-4000-8000-000000000001' \gset
SELECT gen_random_uuid() AS trace,gen_random_uuid() AS decision,gen_random_uuid() AS rating,
 gen_random_uuid() AS request,gen_random_uuid() AS obligation,gen_random_uuid() AS reviewer_key \gset
UPDATE cases SET last_sequence=4,sms_consent=true,control_version=4,assignment=7,owner='otto' WHERE id=:'c';
INSERT INTO web_requests(workspace_id,case_id,request_id,action,receipt_id,actor_id,result)
VALUES(:'w',:'c',:'request','schedule',:'decision',NULL,
 jsonb_build_object('request_id',:'request','receipt_id',:'decision','version',4,'status','accepted')),
 (:'w',:'c',:'reviewer_key','feedback',:'rating','20000000-0000-4000-8000-000000000003',
 jsonb_build_object('request_id',:'reviewer_key','receipt_id',:'rating','version',4,'status','accepted'));
INSERT INTO timeline(workspace_id,case_id,sequence,occurred_at,source,audience,body,receipt_id,trace_id)
VALUES(:'w',:'c',2,'2026-12-21 14:00Z','Otto','shared','Historic promise',:'decision',:'trace'),
 (:'w',:'c',3,'2026-12-21 14:00Z','Robin Lee','dispatch','Private historical rating',:'rating',NULL),
 (:'w',:'c',4,'2026-12-21 14:00Z','Private note · Robin Lee','dispatch','Historic staff note',NULL,NULL);
INSERT INTO decision_feedback VALUES(:'w',:'c',2,'helpful',:'rating');
INSERT INTO commitments(workspace_id,case_id,id,due_at,purpose,status,generation,trace_id)
 VALUES(:'w',:'c',:'obligation','2026-12-21 18:30Z','delay_sms','scheduled',3,:'trace');
INSERT INTO tasks(workspace_id,case_id,kind,status,slot,expires_at,version,interrupt_id)
 SELECT workspace_id,id,'premium','open','premium-am','2026-12-21 14:30Z',control_version,'synthetic:interrupt'
 FROM cases WHERE id='30000000-0000-4000-8000-000000000002';
INSERT INTO events(workspace_id,case_id,reference,case_version,assignment,sequence,event_type,actor_kind,causation_id,occurred_at,payload)
 VALUES(:'w',:'c','OP-1047',4,7,4,'sms.receipt','platform',gen_random_uuid(),now(),jsonb_build_object('trace_id',:'trace'));
INSERT INTO otto.batches(workspace_id,case_id,status,command)
 VALUES(:'w',:'c','committed',jsonb_build_object('request_id',:'request','action','schedule','expected_version',3,'trace_id',:'trace'));
INSERT INTO sms_segment_spend VALUES(gen_random_uuid(),gen_random_uuid(),current_date,1,now());
INSERT INTO sms_optouts(workspace_id,customer_id,simulated)
 SELECT workspace_id,id,false FROM accounts WHERE username='sam';
INSERT INTO sms_inbound(workspace_id,customer_id,simulated,sid,enrollment_id,status)
 SELECT workspace_id,id,false,'provider-tombstone','fixture','stopped' FROM accounts WHERE username='sam';
COMMIT;
\set fresh false
\set dry_run 1
\ir bootstrap.sql
DO $$ BEGIN
 IF (SELECT max(version) FROM otterpost.migrations)<>11 OR to_regnamespace('application') IS NOT NULL
 OR (SELECT count(*) FROM otterpost.decision_feedback)<>1
 THEN RAISE EXCEPTION 'Rollback failed'; END IF;
END $$;
\echo Verified transactional rollback of populated schema 11
\unset dry_run
\ir cutover.sql
SET search_path=otterpost;
DO $$ BEGIN
 IF (SELECT max(version) FROM migrations)<>12
 OR NOT EXISTS(SELECT FROM tasks JOIN application.approvals a ON a.task_id=tasks.id
   WHERE handle='synthetic:interrupt' AND status='open')
 OR NOT EXISTS(SELECT FROM application.ratings WHERE rating='helpful' AND comment='Private historical rating')
 OR NOT EXISTS(SELECT FROM application.activity a JOIN commitments c ON a.receipt_id=c.operation_id
   WHERE a.trace_id IS NOT NULL AND c.generation=3 AND c.status='scheduled')
 OR NOT EXISTS(SELECT FROM application.commands WHERE receipt IS NOT NULL)
 OR NOT EXISTS(SELECT FROM application.relay WHERE envelope->'payload'?'trace_id')
 OR NOT EXISTS(SELECT FROM timeline WHERE audience='dispatch' AND body='Historic staff note')
 OR EXISTS(SELECT FROM timeline WHERE body='Private historical rating')
 OR EXISTS(SELECT FROM events WHERE payload?'trace_id')
 OR (SELECT count(*) FROM sms_optouts)<>1 OR (SELECT count(*) FROM sms_inbound)<>1
 OR (SELECT sum(segments) FROM sms_segment_spend)<>1
 OR EXISTS(SELECT FROM (VALUES('portal_app','otto'),('portal_app','otterpost'),('portal_app','checkpoints'),
   ('otterpost_app','application'),('otterpost_app','otto'),('otto_app','application'),('otto_app','otterpost')) t(login,store)
   WHERE has_schema_privilege(login,store,'USAGE'))
 THEN RAISE EXCEPTION 'Reconciliation failure'; END IF;
END $$;
\echo Verified upgrade, audience, author, receipt, approval, STOP, SID, spend and role fences
