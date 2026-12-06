-- Seed the lab devices into managed_node (idempotent: ON CONFLICT DO NOTHING).
-- Run against the PROD postgres:
--   Get-Content docker\lab\seed-nodes.sql | docker compose -f docker-compose.prod.yml exec -T postgres psql -U infra -d infra

INSERT INTO managed_node (id, name, vendor, model, tenant_id, mgmt_endpoint, status, capabilities, labels, created_at) VALUES
  ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'sw1',        'cisco_ios',    'Catalyst 9300 (lab FRR)', 't1', 'https://sw1.clab',        'up', '["net","os"]',       '{"site":"lab","role":"core-switch"}', now()),
  ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 'rtr1',       'cisco_ios',    'ISR 4451 (lab FRR)',      't1', 'https://rtr1.clab',       'up', '["net"]',            '{"site":"lab","role":"edge-router"}', now()),
  ('cccccccc-cccc-4ccc-8ccc-cccccccccccc', 'nfs1',       'nfs_ganesha',  'NFS-Ganesha export',      't1', 'nfs://nfs1.clab/exports', 'up', '["nas"]',            '{"site":"lab","role":"nfs-server"}',  now()),
  ('dddddddd-dddd-4ddd-8ddd-dddddddddddd', 'iscsi1',     'netapp_ontap', 'ONTAP-sim target',        't1', 'https://iscsi1.clab',     'up', '["san"]',            '{"site":"lab","role":"iscsi-target"}',now()),
  ('eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee', 'san-array-01','netapp_ontap','AFF A250 (SNMP sim)',     't1', 'snmp://snmp-san:161',     'up', '["san"]',            '{"site":"lab","role":"san-array"}',   now())
ON CONFLICT (id) DO NOTHING;

INSERT INTO node_relationship (id, from_node_id, to_node_id, relationship_type, metadata) VALUES
  ('11111111-1111-4111-1111-111111111111', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 'uplink',  '{"port":"eth1"}'),
  ('22222222-2222-4222-2222-222222222222', 'cccccccc-cccc-4ccc-8ccc-cccccccccccc', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'uplink',  '{"port":"eth1"}'),
  ('33333333-3333-4333-3333-333333333333', 'dddddddd-dddd-4ddd-8ddd-dddddddddddd', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'uplink',  '{"port":"eth1"}'),
  ('44444444-4444-4444-4444-444444444444', 'cccccccc-cccc-4ccc-8ccc-cccccccccccc', 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'exports', '{"export":"/exports"}')
ON CONFLICT (id) DO NOTHING;
