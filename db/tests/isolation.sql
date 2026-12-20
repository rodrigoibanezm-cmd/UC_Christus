\set ON_ERROR_STOP on
SET search_path = uc, pg_catalog;
SET ROLE uc_runtime;
-- No context: default deny.
DO $$ BEGIN
    IF (SELECT count(*) FROM studies) <> 0 THEN RAISE EXCEPTION 'missing context leaked'; END IF;
END $$;
BEGIN;
SELECT set_config('uc.tenant_id','10000000-0000-0000-0000-000000000001',true),
       set_config('uc.actor_id','20000000-0000-0000-0000-000000000001',true);
DO $$
DECLARE a uuid := '10000000-0000-0000-0000-000000000001';
        b uuid := '10000000-0000-0000-0000-000000000002';
        k uuid := '60000000-0000-0000-0000-000000000001';
        run uuid;
BEGIN
    IF (SELECT count(*) FROM studies) <> 1 THEN RAISE EXCEPTION 'tenant read scope'; END IF;
    IF EXISTS (SELECT 1 FROM studies WHERE tenant_id=b) THEN RAISE EXCEPTION 'cross read'; END IF;
    BEGIN
        INSERT INTO studies (tenant_id,study_code,version,reference_date) VALUES (b,'DENIED',1,current_date);
        RAISE EXCEPTION 'cross insert allowed';
    EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    BEGIN
        UPDATE studies SET status='draft',published_at=NULL WHERE tenant_id=a;
        RAISE EXCEPTION 'published edit allowed';
    EXCEPTION WHEN check_violation THEN NULL; END;
    BEGIN
        UPDATE study_criteria SET parameters='{"changed":true}' WHERE tenant_id=a;
        RAISE EXCEPTION 'published criterion edit allowed';
    EXCEPTION WHEN check_violation THEN NULL; END;
    BEGIN
        INSERT INTO studies (tenant_id,study_code,version,reference_date) VALUES (a,'DENIED',1,current_date);
        RAISE EXCEPTION 'integration published study';
    EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    run := start_run(a,k,'integration');
    IF run <> start_run(a,k,'integration') THEN RAISE EXCEPTION 'retry duplicated run'; END IF;
    IF (SELECT count(*) FROM execution_journal WHERE run_id=run) <> 1 THEN RAISE EXCEPTION 'retry duplicated journal'; END IF;
    INSERT INTO execution_journal (tenant_id,run_id,idempotency_key,actor_id,stage,event_type,reason_code)
    VALUES (a,run,gen_random_uuid(),current_actor(),'privacy','bloqueado_privacidad','test_block');
    IF (SELECT max(sequence) FROM execution_journal WHERE run_id=run) <> 2 THEN RAISE EXCEPTION 'sequence wrong'; END IF;
    BEGIN
        UPDATE execution_journal SET reason_code='changed' WHERE run_id=run;
        RAISE EXCEPTION 'journal mutable';
    EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    BEGIN
        DELETE FROM execution_journal WHERE run_id=run;
        RAISE EXCEPTION 'journal delete allowed';
    EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    BEGIN
        INSERT INTO execution_runs (tenant_id,idempotency_key,source_actor_id,source_role)
        VALUES (a,gen_random_uuid(),current_actor(),'integration');
        SET CONSTRAINTS run_requires_journal IMMEDIATE;
        RAISE EXCEPTION 'run without journal allowed';
    EXCEPTION WHEN check_violation THEN NULL; END;
    BEGIN
        INSERT INTO clinical_notes (tenant_id,run_id,source_note_code,revision,patient_code,physician_actor_id,
            identifier_type,biological_sex_code,redacted_text,privacy_version)
        VALUES (a,run,'TEST_CROSS',1,'PAC-001','20000000-0000-0000-0000-000000000004','test','test','safe','v1');
        RAISE EXCEPTION 'cross physician FK allowed';
    EXCEPTION WHEN foreign_key_violation THEN NULL; END;
    PERFORM set_config('uc.tenant_id',b::text,true);
    IF EXISTS (SELECT 1 FROM studies) THEN RAISE EXCEPTION 'actor lacks membership in B'; END IF;
    BEGIN
        PERFORM start_run(b,gen_random_uuid(),'integration');
        RAISE EXCEPTION 'cross start allowed';
    EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    PERFORM set_config('uc.tenant_id',a::text,true);
END $$;
COMMIT;
-- Transaction-local context must not leak to a reused connection.
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM studies) OR EXISTS (SELECT 1 FROM execution_journal)
        THEN RAISE EXCEPTION 'pooled context leaked'; END IF;
END $$;
BEGIN;
SELECT set_config('uc.tenant_id','10000000-0000-0000-0000-000000000002',true),
       set_config('uc.actor_id','20000000-0000-0000-0000-000000000002',true);
DO $$ BEGIN
    IF (SELECT count(*) FROM studies) <> 1 OR EXISTS (SELECT 1 FROM execution_journal)
        THEN RAISE EXCEPTION 'B isolation failed'; END IF;
    PERFORM start_run(current_tenant(),gen_random_uuid(),'integration');
END $$;
ROLLBACK;
BEGIN;
SELECT set_config('uc.tenant_id','10000000-0000-0000-0000-000000000002',true),
       set_config('uc.actor_id','20000000-0000-0000-0000-000000000002',true);
DO $$ BEGIN
    IF EXISTS (SELECT 1 FROM execution_runs) OR EXISTS (SELECT 1 FROM execution_journal)
        THEN RAISE EXCEPTION 'rollback failed'; END IF;
END $$;
COMMIT;
RESET ROLE;
SET ROLE uc_auditor;
BEGIN;
SELECT set_config('uc.tenant_id','10000000-0000-0000-0000-000000000001',true),
       set_config('uc.actor_id','20000000-0000-0000-0000-000000000005',true);
DO $$ BEGIN
    IF (SELECT count(*) FROM execution_journal) <> 2 THEN RAISE EXCEPTION 'auditor trace incomplete'; END IF;
    BEGIN
        PERFORM count(*) FROM clinical_notes;
        RAISE EXCEPTION 'auditor read note body';
    EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    BEGIN
        PERFORM start_run(current_tenant(),gen_random_uuid(),'integration');
        RAISE EXCEPTION 'auditor mutation allowed';
    EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    PERFORM set_config('uc.tenant_id','10000000-0000-0000-0000-000000000002',true);
    IF EXISTS (SELECT 1 FROM studies) THEN RAISE EXCEPTION 'auditor cross tenant'; END IF;
END $$;
COMMIT;
RESET ROLE;
SELECT 'isolation and journal checks passed' AS result;
