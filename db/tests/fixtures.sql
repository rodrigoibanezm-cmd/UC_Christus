-- Synthetic fixtures only. Run as test database administrator.
SET search_path = uc, pg_catalog;
INSERT INTO tenants (tenant_id,tenant_code) VALUES
('10000000-0000-0000-0000-000000000001','TEST_A'),
('10000000-0000-0000-0000-000000000002','TEST_B');
INSERT INTO actors (actor_id,subject_ref) VALUES
('20000000-0000-0000-0000-000000000001','30000000-0000-0000-0000-000000000001'),
('20000000-0000-0000-0000-000000000002','30000000-0000-0000-0000-000000000002'),
('20000000-0000-0000-0000-000000000003','30000000-0000-0000-0000-000000000003'),
('20000000-0000-0000-0000-000000000004','30000000-0000-0000-0000-000000000004'),
('20000000-0000-0000-0000-000000000005','30000000-0000-0000-0000-000000000005');
INSERT INTO tenant_memberships (tenant_id,actor_id,role_code) VALUES
('10000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001','integration'),
('10000000-0000-0000-0000-000000000002','20000000-0000-0000-0000-000000000002','integration'),
('10000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000003','physician'),
('10000000-0000-0000-0000-000000000002','20000000-0000-0000-0000-000000000004','physician'),
('10000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000005','auditor');
-- Identical logical IDs across tenants intentionally exercise composite keys.
INSERT INTO studies (tenant_id,study_version_id,study_code,version,reference_date)
SELECT tenant_id,'40000000-0000-0000-0000-000000000001','TEST',1,'2026-12-16' FROM tenants;
INSERT INTO study_criteria (tenant_id,study_version_id,criterion_id,criterion_code,kind,rule_type,parameters,ordinal)
SELECT tenant_id,study_version_id,'50000000-0000-0000-0000-000000000001','TEST_AGE','inclusion','range','{}',1 FROM studies;
UPDATE studies SET status='published',published_at=clock_timestamp();
