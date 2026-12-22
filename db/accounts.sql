-- Synthetic accounts for the loopback demo only.
INSERT INTO accounts (workspace_id, id, username, display_name, role, password_hash)
VALUES
('10000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000001',
 'alex', 'Alex Morgan', 'customer',
 '$argon2id$v=19$m=65536,t=3,p=4$0Bq6t0pRKB003FLU8jJ/Nw$sqYnitKX3sV0uinGFEoC2KNXo+lyxCWKnrpMKJJe2dI'),
('10000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000002',
 'sam', 'Sam Patel', 'customer',
 '$argon2id$v=19$m=65536,t=3,p=4$ZxpjL1Je5IPUR0UG9ps1+A$ErF6V987454vNZjPaQ317QPjE8vDdrblW+Mih5lZU6s'),
('10000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000003',
 'dispatch', 'Robin Lee', 'operator',
 '$argon2id$v=19$m=65536,t=3,p=4$Dq7M/gMILcg4y3jvht+M5w$2vh5Gwmd5IRDGuLW+0rN7bfHoGYoqEmQjzrxJDyccnE')
ON CONFLICT DO NOTHING;

INSERT INTO shipments (workspace_id, customer_id, reference, eta)
VALUES ('10000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000002',
        'OP-1052', '2026-12-21 19:00+00')
ON CONFLICT DO NOTHING;

INSERT INTO cases (workspace_id, id, shipment_id, issue, last_sequence)
SELECT workspace_id, '30000000-0000-4000-8000-000000000002', id, 'missed_delivery', 1
FROM shipments WHERE workspace_id = '10000000-0000-4000-8000-000000000001' AND reference = 'OP-1052'
ON CONFLICT DO NOTHING;

INSERT INTO timeline (workspace_id, case_id, sequence, occurred_at, source, audience, body)
VALUES ('10000000-0000-4000-8000-000000000001', '30000000-0000-4000-8000-000000000002',
        1, '2026-12-21 14:00+00', 'Depot', 'shared', 'Your parcel has left the depot.')
ON CONFLICT DO NOTHING;

-- A second investigation for Sam exercises case selection and stream scoping.
INSERT INTO shipments (workspace_id, customer_id, reference, eta)
VALUES ('10000000-0000-4000-8000-000000000001', '20000000-0000-4000-8000-000000000002',
        'OP-1061', '2026-12-21 16:00+00')
ON CONFLICT DO NOTHING;
INSERT INTO cases (workspace_id, id, shipment_id, issue, last_sequence)
SELECT workspace_id, '30000000-0000-4000-8000-000000000003', id, 'missed_delivery', 1
FROM shipments WHERE workspace_id = '10000000-0000-4000-8000-000000000001' AND reference = 'OP-1061'
ON CONFLICT DO NOTHING;
INSERT INTO timeline (workspace_id, case_id, sequence, occurred_at, source, audience, body)
VALUES ('10000000-0000-4000-8000-000000000001', '30000000-0000-4000-8000-000000000003',
        1, '2026-12-21 14:00+00', 'Depot', 'shared', 'The driver has collected your second parcel.')
ON CONFLICT DO NOTHING;
