-- Give Alex another parcel, out for delivery now, on whatever day the demo clock says. Data only,
-- for showing what Otto still knows on a customer's next parcel. Running it twice changes nothing.
\set ON_ERROR_STOP on
BEGIN;
\ir settings.sql
\getenv enabled OTTO_ENABLED
SET LOCAL search_path=otterpost;
INSERT INTO shipments(workspace_id,customer_id,reference,eta,scan_at)
SELECT id,'20000000-0000-4000-8000-000000000001','OP-1094',date_trunc('hour',clock_at)+interval '3 hours',clock_at
FROM workspaces WHERE id='10000000-0000-4000-8000-000000000001' ON CONFLICT DO NOTHING;
WITH added AS (
 INSERT INTO cases(workspace_id,id,shipment_id,issue,last_sequence,owner)
 SELECT workspace_id,'30000000-0000-4000-8000-000000000004',id,'missed_delivery',1,
  CASE WHEN :'enabled'='true' THEN :'principal' ELSE 'operator' END
 FROM shipments WHERE workspace_id='10000000-0000-4000-8000-000000000001' AND reference='OP-1094'
 ON CONFLICT DO NOTHING RETURNING workspace_id,id
)
INSERT INTO timeline(workspace_id,case_id,sequence,occurred_at,source,audience,body)
SELECT a.workspace_id,a.id,1,w.clock_at,'Depot','shared','Your parcel has left the depot.'
FROM added a JOIN workspaces w ON w.id=a.workspace_id;
\ir depots.sql
COMMIT;
