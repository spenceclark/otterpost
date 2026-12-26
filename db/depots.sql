-- Which depot handles each demo parcel, because Logistics doesn't say. A choice Dispatch has made stays.
INSERT INTO application.parcel_depots(workspace_id,reference,depot,set_by,clock_at)
SELECT s.workspace_id,s.reference,CASE s.reference WHEN 'OP-1052' THEN 'Bromley' ELSE 'Croydon' END,
 'Demo data',w.clock_at
FROM otterpost.shipments s JOIN otterpost.workspaces w ON w.id=s.workspace_id
WHERE s.workspace_id='10000000-0000-4000-8000-000000000001' ON CONFLICT DO NOTHING;
