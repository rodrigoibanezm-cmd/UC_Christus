\set ON_ERROR_STOP on
SET search_path = uc, pg_catalog;
SET ROLE uc_runtime;
BEGIN;
SELECT set_config('uc.tenant_id','10000000-0000-0000-0000-000000000002',true),
       set_config('uc.actor_id','20000000-0000-0000-0000-000000000002',true);
INSERT INTO clinical_notes (tenant_id,run_id,note_id,source_note_code,revision,patient_code,physician_actor_id,
    identifier_type,biological_sex_code,redacted_text,privacy_version)
VALUES (current_tenant(),start_run(current_tenant(),'60000000-0000-0000-0000-000000000003','integration'),'70000000-0000-0000-0000-000000000002','TEST_NOTE',1,'PAC-001',
    '20000000-0000-0000-0000-000000000004','test','test','Edad 55.','v1');
COMMIT;
BEGIN;
SELECT set_config('uc.tenant_id','10000000-0000-0000-0000-000000000001',true),
       set_config('uc.actor_id','20000000-0000-0000-0000-000000000001',true);
DO $$
DECLARE a uuid := current_tenant();
        b uuid := '10000000-0000-0000-0000-000000000002';
        physician uuid := '20000000-0000-0000-0000-000000000003';
        note uuid := '70000000-0000-0000-0000-000000000001';
        other_note uuid := '70000000-0000-0000-0000-000000000002';
        study uuid := '40000000-0000-0000-0000-000000000001';
        criterion uuid := '50000000-0000-0000-0000-000000000001';
        ev uuid := '80000000-0000-0000-0000-000000000001';
        alert uuid := '90000000-0000-0000-0000-000000000001';
        run uuid;
        fact uuid;
        evidence uuid;
BEGIN
    run := start_run(a,'60000000-0000-0000-0000-000000000002','integration');
    INSERT INTO clinical_notes (tenant_id,run_id,note_id,source_note_code,revision,patient_code,physician_actor_id,
        identifier_type,biological_sex_code,redacted_text,privacy_version)
    VALUES (a,run,note,'TEST_NOTE',1,'PAC-001',physician,'test','test','Edad 55.','v1');
    BEGIN
        INSERT INTO evaluations (tenant_id,run_id,note_id,study_version_id,engine_versions,input_fingerprint)
        VALUES (a,run,other_note,study,'{}',repeat('a',64));
        RAISE EXCEPTION 'cross tenant note allowed';
    EXCEPTION WHEN foreign_key_violation THEN NULL; END;
    INSERT INTO evaluations (tenant_id,evaluation_id,run_id,note_id,study_version_id,engine_versions,input_fingerprint)
    VALUES (a,ev,run,note,study,'{}',repeat('a',64));
    INSERT INTO clinical_facts (tenant_id,evaluation_id,field_code,state,normalized_value,unit,source)
    VALUES (a,ev,'age','accepted','55','years','deterministic') RETURNING fact_id INTO fact;
    BEGIN
        INSERT INTO evidence_fragments (tenant_id,evaluation_id,start_offset,end_offset,literal_text,origin_verified)
        VALUES (a,ev,5,7,'99',true);
        RAISE EXCEPTION 'fabricated evidence accepted';
    EXCEPTION WHEN check_violation THEN NULL; END;
    INSERT INTO evidence_fragments (tenant_id,evaluation_id,start_offset,end_offset,literal_text,origin_verified)
    VALUES (a,ev,5,7,'55',true) RETURNING evidence_id INTO evidence;
    INSERT INTO fact_evidence VALUES (a,ev,fact,evidence);
    -- Certification must reject incomplete facts even with one valid citation.
    BEGIN
        UPDATE evaluations SET pipeline_status='p1_validado' WHERE evaluation_id=ev;
        RAISE EXCEPTION 'incomplete P1 accepted';
    EXCEPTION WHEN check_violation THEN NULL; END;
    INSERT INTO clinical_facts (tenant_id,evaluation_id,field_code,state,source)
    SELECT a,ev,field,'missing','deterministic' FROM unnest(ARRAY[
        'sex','diagnosis_type','diagnosis_date','hba1c','vfg','pregnancy','insulin_current','other_study']) AS field;
    UPDATE evaluations SET pipeline_status='p1_validado' WHERE evaluation_id=ev;
    INSERT INTO criterion_results VALUES (a,ev,study,criterion,'cumple','test_age');
    INSERT INTO criterion_facts VALUES (a,ev,criterion,fact);
    UPDATE evaluations SET pipeline_status='p2_evaluado',result='candidato',completed_at=clock_timestamp()
    WHERE tenant_id=a AND evaluation_id=ev;
    BEGIN
        UPDATE evaluations SET result='no_candidato' WHERE evaluation_id=ev;
        RAISE EXCEPTION 'computed result overwritten';
    EXCEPTION WHEN check_violation THEN NULL; END;
    BEGIN
        INSERT INTO medical_alerts (tenant_id,evaluation_id,source_tenant_id,destination_tenant_id,
            physician_actor_id,message,template_version)
        VALUES (a,ev,a,b,physician,alert_message(a,ev),'alert-est01-1.0.0');
        RAISE EXCEPTION 'cross tenant delivery allowed';
    EXCEPTION WHEN check_violation THEN NULL; END;
    BEGIN
        INSERT INTO medical_alerts (tenant_id,evaluation_id,source_tenant_id,destination_tenant_id,
            physician_actor_id,message,template_version)
        VALUES (a,ev,a,a,'20000000-0000-0000-0000-000000000004',alert_message(a,ev),'alert-est01-1.0.0');
        RAISE EXCEPTION 'wrong physician allowed';
    EXCEPTION WHEN check_violation THEN NULL; END;
    BEGIN
        INSERT INTO medical_alerts (tenant_id,evaluation_id,source_tenant_id,destination_tenant_id,
            physician_actor_id,message,template_version)
        VALUES (a,ev,a,a,physician,repeat('word ',61),'alert-est01-1.0.0');
        RAISE EXCEPTION 'overlong message allowed';
    EXCEPTION WHEN check_violation THEN NULL; END;
    BEGIN
        INSERT INTO medical_alerts (tenant_id,evaluation_id,source_tenant_id,destination_tenant_id,
            physician_actor_id,message,template_version)
        VALUES (a,ev,a,a,physician,'PAC-001 texto no autorizado','alert-est01-1.0.0');
        RAISE EXCEPTION 'arbitrary message allowed';
    EXCEPTION WHEN check_violation THEN NULL; END;
    INSERT INTO medical_alerts (tenant_id,alert_id,evaluation_id,source_tenant_id,destination_tenant_id,
        physician_actor_id,message,template_version)
    VALUES (a,alert,ev,a,a,physician,alert_message(a,ev),'alert-est01-1.0.0');
    UPDATE evaluations SET pipeline_status='aviso_generado' WHERE evaluation_id=ev;
    BEGIN
        INSERT INTO alert_events (tenant_id,alert_id,actor_id,event_type,idempotency_key)
        VALUES (a,alert,physician,'visto',gen_random_uuid());
        RAISE EXCEPTION 'integration impersonated physician';
    EXCEPTION WHEN check_violation THEN NULL; END;
END $$;
COMMIT;
BEGIN;
SELECT set_config('uc.tenant_id','10000000-0000-0000-0000-000000000001',true),
       set_config('uc.actor_id','20000000-0000-0000-0000-000000000003',true);
INSERT INTO alert_events (tenant_id,alert_id,actor_id,event_type,idempotency_key)
VALUES (current_tenant(),'90000000-0000-0000-0000-000000000001',current_actor(),'visto',gen_random_uuid());
COMMIT;
RESET ROLE;
SELECT 'clinical integrity and delivery checks passed' AS result;
