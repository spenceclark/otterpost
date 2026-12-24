\set ON_ERROR_STOP on
SELECT to_regclass('otterpost.migrations') IS NULL AS new_demo \gset
\ir bootstrap.sql
BEGIN;
SET LOCAL search_path=application;
CREATE TABLE IF NOT EXISTS investigations (
    workspace_id uuid NOT NULL, case_id uuid NOT NULL, customer_id uuid NOT NULL,
    reference text NOT NULL, customer_name text NOT NULL,
    revision bigint NOT NULL DEFAULT 0, document jsonb NOT NULL DEFAULT '{}',
    lease uuid, lease_until timestamptz, retry_at timestamptz, failures int NOT NULL DEFAULT 0,
    PRIMARY KEY(workspace_id,case_id), UNIQUE(workspace_id,reference)
);
CREATE TABLE IF NOT EXISTS investigation_receipts (
    workspace_id uuid NOT NULL, case_id uuid NOT NULL, actor_id uuid NOT NULL,
    request_id uuid PRIMARY KEY, fingerprint text NOT NULL, result jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY(workspace_id,case_id) REFERENCES investigations
);
GRANT SELECT,INSERT,UPDATE ON investigations TO portal_app;
GRANT SELECT,INSERT ON investigation_receipts TO portal_app;
INSERT INTO migrations(version) VALUES(4) ON CONFLICT DO NOTHING;
-- Separate local fixture. Never change a populated workspace or enrol existing promises.
\if :new_demo
SET LOCAL search_path=otterpost;
INSERT INTO accounts(workspace_id,id,username,display_name,role,password_hash)
VALUES (:'workspace','20000000-0000-4000-8000-000000000004','terri','Terri Walsh','operator',
'$argon2id$v=19$m=65536,t=3,p=4$eE/i5ipd2JOoGeGuP4nEmg$PKyVboDjOJhCKpAXY2WZhmaia11ptKJ0doVDYUc38mk');
UPDATE workspaces SET clock_at='2026-12-21 19:15+00' WHERE id=:'workspace';
UPDATE shipments SET reference='OP-1082',eta='2026-12-21 20:00+00',scan_at='2026-12-21 14:00+00'
WHERE workspace_id=:'workspace' AND reference='OP-1047';
INSERT INTO application.investigations(workspace_id,case_id,customer_id,reference,customer_name)
VALUES (:'workspace','30000000-0000-4000-8000-000000000001',
'20000000-0000-4000-8000-000000000001','OP-1082','Alex Morgan');
\endif
COMMIT;
