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
('20000000-0000-0000-0000-000000000005','30000000-0000-0000-0000-000000000005'),
('20000000-0000-0000-0000-000000000006','30000000-0000-0000-0000-000000000006'),
('20000000-0000-0000-0000-000000000007','30000000-0000-0000-0000-000000000007');
INSERT INTO tenant_memberships (tenant_id,actor_id,role_code) VALUES
('10000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000001','integration'),
('10000000-0000-0000-0000-000000000002','20000000-0000-0000-0000-000000000002','integration'),
('10000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000003','physician'),
('10000000-0000-0000-0000-000000000002','20000000-0000-0000-0000-000000000004','physician'),
('10000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000005','auditor'),
('10000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000006','scientific'),
('10000000-0000-0000-0000-000000000001','20000000-0000-0000-0000-000000000007','physician');
-- Identical logical IDs across tenants intentionally exercise composite keys.
-- Configuration writes also require a valid actor context.
BEGIN;
SET LOCAL ROLE uc_runtime;
DO $$
DECLARE i integer;
        t uuid;
        a uuid;
BEGIN
    FOR i IN 1..2 LOOP
        t := ('10000000-0000-0000-0000-00000000000' || i)::uuid;
        a := ('20000000-0000-0000-0000-00000000000' || i)::uuid;
        PERFORM set_config('uc.tenant_id',t::text,true);
        PERFORM set_config('uc.actor_id',a::text,true);
        INSERT INTO studies (tenant_id,study_version_id,study_code,version,reference_date)
        VALUES (t,'40000000-0000-0000-0000-000000000001','TEST',1,'2026-12-16');
        INSERT INTO study_criteria (tenant_id,study_version_id,criterion_id,criterion_code,kind,rule_type,parameters,ordinal)
        VALUES (t,'40000000-0000-0000-0000-000000000001','50000000-0000-0000-0000-000000000001',
            'edad','inclusion','range','{}',1);
        UPDATE studies SET status='published',published_at=clock_timestamp() WHERE tenant_id=t;
    END LOOP;
END $$;
COMMIT;
