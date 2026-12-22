-- The first fixture starts with a missed delivery and an open investigation.
SET LOCAL search_path = otterpost;
SELECT NOT EXISTS(SELECT FROM workspaces WHERE id='10000000-0000-4000-8000-000000000001') AS fresh \gset
INSERT INTO workspaces (id, clock_at)
VALUES ('10000000-0000-4000-8000-000000000001', '2026-12-21 14:00+00')
ON CONFLICT DO NOTHING;
\ir accounts.sql

INSERT INTO shipments (workspace_id, customer_id, reference, eta)
VALUES ('10000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000001',
        'OP-1047', '2026-12-21 18:00+00')
ON CONFLICT DO NOTHING;

INSERT INTO cases (workspace_id, id, shipment_id, issue, last_sequence)
SELECT workspace_id, '30000000-0000-4000-8000-000000000001', id, 'missed_delivery', 1
FROM shipments WHERE workspace_id = '10000000-0000-4000-8000-000000000001' AND reference = 'OP-1047'
ON CONFLICT DO NOTHING;

INSERT INTO timeline (workspace_id, case_id, sequence, occurred_at, source, audience, body)
VALUES ('10000000-0000-4000-8000-000000000001', '30000000-0000-4000-8000-000000000001',
        1, '2026-12-21 14:00+00', 'Depot', 'shared',
        'Your parcel is back out for delivery after yesterday’s delay.')
ON CONFLICT DO NOTHING;
\getenv enabled OTTO_ENABLED
\if :fresh
    \if :enabled
        UPDATE cases SET owner='otto' WHERE workspace_id='10000000-0000-4000-8000-000000000001';
    \endif
\endif
