-- Set up the Alex, Robin and Terri story on a new local workspace: an evening delivery,
-- a second operator and a clock at 19:15. Otto runs exactly as he does everywhere else.
\set ON_ERROR_STOP on
SELECT to_regclass('otterpost.migrations') IS NULL AS new_demo \gset
\ir bootstrap.sql
\if :new_demo
BEGIN;
SET LOCAL search_path=otterpost;
INSERT INTO accounts(workspace_id,id,username,display_name,role,password_hash)
VALUES (:'workspace','20000000-0000-4000-8000-000000000004','terri','Terri Walsh','operator',
'$argon2id$v=19$m=65536,t=3,p=4$eE/i5ipd2JOoGeGuP4nEmg$PKyVboDjOJhCKpAXY2WZhmaia11ptKJ0doVDYUc38mk');
UPDATE workspaces SET clock_at='2026-12-21 19:15+00' WHERE id=:'workspace';
UPDATE shipments SET reference='OP-1082',eta='2026-12-21 20:00+00',scan_at='2026-12-21 14:00+00'
WHERE workspace_id=:'workspace' AND reference='OP-1047';
\ir depots.sql
COMMIT;
\endif
