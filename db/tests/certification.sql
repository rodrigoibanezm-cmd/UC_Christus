\set ON_ERROR_STOP on
SET search_path=uc,pg_catalog;
SET ROLE uc_runtime;
BEGIN;
SELECT set_config('uc.tenant_id','10000000-0000-0000-0000-000000000001',true),
       set_config('uc.actor_id','20000000-0000-0000-0000-000000000001',true);
DO $$
DECLARE t uuid:=current_tenant(); rid uuid; n uuid; e uuid; f uuid; v uuid;
        s uuid:='40000000-0000-0000-0000-000000000001';
        c uuid:='50000000-0000-0000-0000-000000000001';
BEGIN
 rid:=start_run(t,gen_random_uuid(),'integration');
 INSERT INTO clinical_notes(tenant_id,run_id,source_note_code,revision,patient_code,physician_actor_id,
     identifier_type,biological_sex_code,redacted_text,privacy_version)
 VALUES(t,rid,'CERT_TEST',1,'PAC-999','20000000-0000-0000-0000-000000000003','7','1','Edad 55.','test')
 RETURNING note_id INTO n;
 BEGIN
   INSERT INTO evaluations(tenant_id,run_id,note_id,study_version_id,pipeline_status,engine_versions,input_fingerprint)
   VALUES(t,rid,n,s,'p1_validado','{}',repeat('a',64));
   RAISE EXCEPTION 'initial certification bypass';
 EXCEPTION WHEN check_violation THEN NULL; END;
 INSERT INTO evaluations(tenant_id,run_id,note_id,study_version_id,engine_versions,input_fingerprint)
 VALUES(t,rid,n,s,'{}',repeat('a',64)) RETURNING evaluation_id INTO e;
 BEGIN
   UPDATE evaluations SET pipeline_status='p2_evaluado',result='candidato',completed_at=clock_timestamp()
   WHERE evaluation_id=e;
   RAISE EXCEPTION 'P2 bypass';
 EXCEPTION WHEN check_violation THEN NULL; END;
 BEGIN
   INSERT INTO clinical_facts(tenant_id,evaluation_id,field_code,state,source)
   VALUES(t,e,'unknown','missing','deterministic');
   RAISE EXCEPTION 'unknown field accepted';
 EXCEPTION WHEN check_violation THEN NULL; END;
 BEGIN
   INSERT INTO clinical_facts(tenant_id,evaluation_id,field_code,state,normalized_value,unit,source)
   VALUES(t,e,'age','accepted','"55"','years','deterministic');
   RAISE EXCEPTION 'wrong fact type accepted';
 EXCEPTION WHEN check_violation THEN NULL; END;
 INSERT INTO clinical_facts(tenant_id,evaluation_id,field_code,state,normalized_value,unit,source)
 VALUES(t,e,'age','accepted','55','years','deterministic') RETURNING fact_id INTO f;
 INSERT INTO clinical_facts(tenant_id,evaluation_id,field_code,state,source)
 SELECT t,e,field,'missing','deterministic' FROM unnest(ARRAY[
 'sex','diagnosis_type','diagnosis_date','hba1c','vfg','pregnancy','insulin_current','other_study']) field;
 BEGIN
   UPDATE evaluations SET pipeline_status='p1_validado' WHERE evaluation_id=e;
   RAISE EXCEPTION 'nine facts without accepted evidence certified';
 EXCEPTION WHEN check_violation THEN NULL; END;
 INSERT INTO evidence_fragments(tenant_id,evaluation_id,start_offset,end_offset,literal_text,origin_verified)
 VALUES(t,e,5,7,'55',true) RETURNING evidence_id INTO v;
 INSERT INTO fact_evidence VALUES(t,e,f,v);
 UPDATE evaluations SET pipeline_status='p1_validado' WHERE evaluation_id=e;
 IF NOT p1_complete(t,e) THEN RAISE EXCEPTION 'complete P1 rejected'; END IF;
 BEGIN
   INSERT INTO evidence_fragments(tenant_id,evaluation_id,start_offset,end_offset,literal_text,origin_verified)
   VALUES(t,e,0,4,'Edad',true);
   RAISE EXCEPTION 'late P1 evidence accepted';
 EXCEPTION WHEN check_violation THEN NULL; END;
 BEGIN
   UPDATE evaluations SET pipeline_status='p1_en_curso' WHERE evaluation_id=e;
   RAISE EXCEPTION 'P1 reopened';
 EXCEPTION WHEN check_violation THEN NULL; END;
 BEGIN
   UPDATE evaluations SET pipeline_status='p2_evaluado',result='candidato',completed_at=clock_timestamp()
   WHERE evaluation_id=e;
   RAISE EXCEPTION 'P2 without criteria accepted';
 EXCEPTION WHEN check_violation THEN NULL; END;
 INSERT INTO criterion_results VALUES(t,e,s,c,'cumple','test');
 BEGIN
   UPDATE evaluations SET pipeline_status='p2_evaluado',result='candidato',completed_at=clock_timestamp()
   WHERE evaluation_id=e;
   RAISE EXCEPTION 'P2 without fact links accepted';
 EXCEPTION WHEN check_violation THEN NULL; END;
 BEGIN
   INSERT INTO criterion_facts VALUES(t,e,c,(SELECT fact_id FROM clinical_facts WHERE evaluation_id=e AND field_code='sex'));
   RAISE EXCEPTION 'irrelevant fact accepted';
 EXCEPTION WHEN check_violation THEN NULL; END;
 INSERT INTO criterion_facts VALUES(t,e,c,f);
 BEGIN
   UPDATE evaluations SET pipeline_status='p2_evaluado',result='no_candidato',completed_at=clock_timestamp()
   WHERE evaluation_id=e;
   RAISE EXCEPTION 'P2 inconsistent aggregate accepted';
 EXCEPTION WHEN check_violation THEN NULL; END;
 UPDATE evaluations SET pipeline_status='p2_evaluado',result='candidato',completed_at=clock_timestamp()
 WHERE evaluation_id=e;
 BEGIN
   UPDATE evaluations SET pipeline_status='error_tecnico' WHERE evaluation_id=e;
   RAISE EXCEPTION 'terminal error transition accepted';
 EXCEPTION WHEN check_violation THEN NULL; END;
 BEGIN
   INSERT INTO criterion_facts VALUES(t,e,c,(SELECT fact_id FROM clinical_facts WHERE evaluation_id=e AND field_code='sex'));
   RAISE EXCEPTION 'late P2 link accepted';
 EXCEPTION WHEN check_violation THEN NULL; END;
END $$;
ROLLBACK;
RESET ROLE;
SELECT 'P1 certification and P2 transition checks passed' AS result;
