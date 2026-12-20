\set ON_ERROR_STOP on
SET search_path = uc, pg_catalog;
SET ROLE uc_runtime;
BEGIN;
SELECT set_config('uc.tenant_id','10000000-0000-0000-0000-000000000001',true),
       set_config('uc.actor_id','20000000-0000-0000-0000-000000000001',true);
DO $$
DECLARE a uuid := current_tenant();
        rid uuid;
        note uuid;
        ev uuid := '80000000-0000-0000-0000-000000000001';
        count_before bigint;
BEGIN
    SELECT run_id INTO STRICT rid FROM evaluations WHERE evaluation_id=ev;
    -- Every successful mutation in clinical.sql has its own automatic event.
    IF (SELECT count(*) FROM execution_journal WHERE run_id=rid) <> 21
        OR (SELECT count(*) FROM execution_journal WHERE run_id=rid AND entity_type IS NOT NULL) <> 20
        OR (SELECT count(DISTINCT entity_type) FROM execution_journal WHERE run_id=rid) <> 9
    THEN RAISE EXCEPTION 'incomplete or duplicated mutation coverage'; END IF;
    IF NOT EXISTS (SELECT 1 FROM execution_journal j JOIN clinical_notes n
        ON n.tenant_id=j.tenant_id AND n.run_id=j.run_id
        WHERE j.run_id=rid AND j.entity_type='clinical_notes'
          AND j.entity_key->>'note_id'=n.note_id::text AND j.evaluation_id IS NULL)
    THEN RAISE EXCEPTION 'note origin trace missing'; END IF;
    IF NOT EXISTS (SELECT 1 FROM execution_journal WHERE run_id=rid AND entity_type='evaluations'
        AND operation='UPDATE' AND entity_state->>'result'='candidato'
        AND entity_state->>'previous_status'='p1_validado')
    THEN RAISE EXCEPTION 'evaluation transition trace missing'; END IF;
    IF NOT EXISTS (SELECT 1 FROM execution_journal WHERE run_id=rid AND entity_type='alert_events'
        AND actor_id='20000000-0000-0000-0000-000000000003' AND event_type='visto')
    THEN RAISE EXCEPTION 'medical actor trace missing'; END IF;
    IF (SELECT count(*) FROM study_journal) <> 3 THEN RAISE EXCEPTION 'study configuration trace missing'; END IF;
    BEGIN
        INSERT INTO execution_journal (tenant_id,run_id,idempotency_key,actor_id,stage,event_type,
            entity_type,entity_key,operation,entity_state)
        VALUES (a,rid,gen_random_uuid(),current_actor(),'p1','fake','clinical_facts','{}','INSERT','{}');
        RAISE EXCEPTION 'runtime forged mutation event';
    EXCEPTION WHEN insufficient_privilege THEN NULL; END;
    BEGIN
        DELETE FROM study_journal;
        RAISE EXCEPTION 'study journal mutable';
    EXCEPTION WHEN insufficient_privilege THEN NULL; END;

    -- Note is independently traceable before any evaluation.
    rid := start_run(a,gen_random_uuid(),'integration');
    INSERT INTO clinical_notes (tenant_id,run_id,source_note_code,revision,patient_code,physician_actor_id,
        identifier_type,biological_sex_code,redacted_text,privacy_version)
    VALUES (a,rid,'PRE_EVAL',1,'PAC-002','20000000-0000-0000-0000-000000000003',
        'test','test','Texto seguro.','v1') RETURNING note_id INTO note;
    IF EXISTS (SELECT 1 FROM evaluations WHERE run_id=rid)
        OR NOT EXISTS (SELECT 1 FROM execution_journal WHERE run_id=rid AND entity_type='clinical_notes'
            AND entity_key->>'note_id'=note::text)
    THEN RAISE EXCEPTION 'pre-evaluation trace missing'; END IF;

    -- A failed transaction must roll back both the business row and event.
    SELECT count(*) INTO count_before FROM execution_journal;
    BEGIN
        rid := start_run(a,gen_random_uuid(),'integration');
        INSERT INTO clinical_notes (tenant_id,run_id,source_note_code,revision,patient_code,physician_actor_id,
            identifier_type,biological_sex_code,redacted_text,privacy_version)
        VALUES (a,rid,'ROLLBACK_NOTE',1,'PAC-003','20000000-0000-0000-0000-000000000003',
            'test','test','Texto seguro.','v1');
        RAISE EXCEPTION 'test rollback' USING ERRCODE='P0002';
    EXCEPTION WHEN no_data_found THEN NULL; END;
    IF EXISTS (SELECT 1 FROM clinical_notes WHERE source_note_code='ROLLBACK_NOTE')
        OR (SELECT count(*) FROM execution_journal) <> count_before
    THEN RAISE EXCEPTION 'atomic rollback failed'; END IF;
    -- Missing ingress must reject the note even if the run row exists.
    BEGIN
        INSERT INTO execution_runs (tenant_id,idempotency_key,source_actor_id,source_role)
        VALUES (a,gen_random_uuid(),current_actor(),'integration') RETURNING run_id INTO rid;
        INSERT INTO clinical_notes (tenant_id,run_id,source_note_code,revision,patient_code,physician_actor_id,
            identifier_type,biological_sex_code,redacted_text,privacy_version)
        VALUES (a,rid,'NO_INGRESS',1,'PAC-003','20000000-0000-0000-0000-000000000003',
            'test','test','Texto seguro.','v1');
        RAISE EXCEPTION 'write without journal allowed';
    EXCEPTION WHEN check_violation THEN NULL; END;
    IF EXISTS (SELECT 1 FROM clinical_notes WHERE source_note_code='NO_INGRESS')
    THEN RAISE EXCEPTION 'unlogged row persisted'; END IF;
END $$;
COMMIT;
RESET ROLE;
SET ROLE uc_auditor;
BEGIN;
SELECT set_config('uc.tenant_id','10000000-0000-0000-0000-000000000001',true),
       set_config('uc.actor_id','20000000-0000-0000-0000-000000000005',true);
DO $$ BEGIN
    IF (SELECT count(*) FROM study_journal) <> 3
        OR EXISTS (SELECT 1 FROM execution_journal WHERE tenant_id<>current_tenant())
        OR NOT EXISTS (SELECT 1 FROM execution_journal WHERE entity_type='clinical_notes' AND evaluation_id IS NULL)
    THEN RAISE EXCEPTION 'auditor trace scope failed'; END IF;
END $$;
COMMIT;
RESET ROLE;
-- Fault injection on the journal itself, not on the business table.
-- The NOT VALID check leaves prior events intact but rejects new note events.
ALTER TABLE execution_journal ADD CONSTRAINT test_journal_failure
    CHECK (entity_type IS DISTINCT FROM 'clinical_notes') NOT VALID;
SET ROLE uc_runtime;
BEGIN;
SELECT set_config('uc.tenant_id','10000000-0000-0000-0000-000000000001',true),
       set_config('uc.actor_id','20000000-0000-0000-0000-000000000001',true);
DO $$
DECLARE rid uuid;
        failed_constraint text;
BEGIN
    rid := start_run(current_tenant(),gen_random_uuid(),'integration');
    BEGIN
        INSERT INTO clinical_notes (tenant_id,run_id,source_note_code,revision,patient_code,physician_actor_id,
            identifier_type,biological_sex_code,redacted_text,privacy_version)
        VALUES (current_tenant(),rid,'P3_FAILURE',1,'PAC-004','20000000-0000-0000-0000-000000000003',
            'test','test','Texto seguro.','v1');
        RAISE EXCEPTION 'journal failure did not stop business write';
    EXCEPTION WHEN check_violation THEN
        GET STACKED DIAGNOSTICS failed_constraint = CONSTRAINT_NAME;
        IF failed_constraint IS DISTINCT FROM 'test_journal_failure' THEN RAISE; END IF;
    END;
    IF EXISTS (SELECT 1 FROM clinical_notes WHERE run_id=rid)
        OR (SELECT count(*) FROM execution_journal WHERE run_id=rid) <> 1
    THEN RAISE EXCEPTION 'journal failure left a partial write'; END IF;
END $$;
COMMIT;
RESET ROLE;
ALTER TABLE execution_journal DROP CONSTRAINT test_journal_failure;
SELECT 'P3 atomic mutation and pre-evaluation trace checks passed' AS result;
