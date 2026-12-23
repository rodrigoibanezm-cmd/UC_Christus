BEGIN;
SET LOCAL search_path = uc, pg_catalog;
-- A semantic window answer is only available in the explicitly versioned
-- synthetic consolidated interpreter; never reinterpret it as a dated event.
CREATE FUNCTION guard_semantic_window() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, uc AS $$
DECLARE v jsonb;
BEGIN
 v:=NEW.normalized_value;
 IF NEW.field_code='other_study' AND NEW.state='accepted' AND v->>'status'='window_answer' THEN
   IF NEW.source<>'llm_extraction' OR NEW.choice_audit->>'reason' IS DISTINCT FROM 'semantic_window_answer'
      OR NOT (v ?& ARRAY['status','recent','start','end','protocol_version'])
      OR (v - ARRAY['status','recent','start','end','protocol_version']) <> '{}'::jsonb
      OR jsonb_typeof(v->'recent') IS DISTINCT FROM 'boolean'
      OR NOT EXISTS (
       SELECT 1 FROM uc.evaluations e
       JOIN uc.studies s USING(tenant_id,study_version_id)
       JOIN uc.study_criteria c USING(tenant_id,study_version_id)
       WHERE e.tenant_id=NEW.tenant_id AND e.evaluation_id=NEW.evaluation_id
       AND e.engine_versions->>'prompt'='gemini-consolidated-v3'
       AND e.engine_versions->>'privacy'='privacy-approved-fixture-1'
       AND e.engine_versions->>'inference_mode' IN ('replay','live')
       AND c.criterion_code='otro_estudio' AND c.rule_type='recent_study'
       AND v->'protocol_version'=to_jsonb(s.version)
       AND v->'start'=to_jsonb((s.reference_date - make_interval(months=>(c.parameters->>'months')::integer))::date)
       AND v->'end'=to_jsonb(s.reference_date)
      ) THEN RAISE EXCEPTION 'semantic window binding mismatch' USING ERRCODE='23514'; END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER semantic_window_guard BEFORE INSERT ON clinical_facts
FOR EACH ROW EXECUTE FUNCTION guard_semantic_window();
REVOKE ALL ON FUNCTION guard_semantic_window() FROM PUBLIC;
COMMIT;
