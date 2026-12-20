BEGIN;
SET LOCAL search_path = uc, pg_catalog;

-- Structural certification, not a claim that the clinical interpretation is true.
ALTER TABLE clinical_facts ADD CONSTRAINT p1_known_field CHECK (field_code IN
 ('age','sex','diagnosis_type','diagnosis_date','hba1c','vfg','pregnancy','insulin_current','other_study'));
ALTER TABLE clinical_facts ADD CONSTRAINT p1_typed_fact CHECK (
 CASE WHEN state <> 'accepted' THEN unit IS NULL
 WHEN field_code='age' THEN jsonb_typeof(normalized_value)='number' AND unit IS NOT DISTINCT FROM 'years'
 WHEN field_code='hba1c' THEN jsonb_typeof(normalized_value)='number' AND unit IS NOT DISTINCT FROM '%'
 WHEN field_code='vfg' THEN jsonb_typeof(normalized_value)='number' AND unit IS NOT DISTINCT FROM 'mL/min'
 WHEN field_code='sex' THEN normalized_value IN ('"1"'::jsonb,'"2"'::jsonb) AND unit IS NULL
 WHEN field_code='diagnosis_type' THEN normalized_value IN ('"E10"'::jsonb,'"E11"'::jsonb) AND unit IS NULL
 WHEN field_code IN ('pregnancy','insulin_current') THEN jsonb_typeof(normalized_value)='boolean' AND unit IS NULL
 ELSE jsonb_typeof(normalized_value)='object' AND unit IS NULL END);

CREATE FUNCTION p1_complete(t uuid,e uuid) RETURNS boolean LANGUAGE sql STABLE
SET search_path = pg_catalog, uc AS $$
 SELECT count(*)=9 AND NOT EXISTS (
   SELECT 1 FROM uc.clinical_facts f WHERE f.tenant_id=t AND f.evaluation_id=e
   AND f.state IN ('accepted','conflicting') AND NOT EXISTS (
     SELECT 1 FROM uc.fact_evidence x JOIN uc.evidence_fragments v
       USING(tenant_id,evaluation_id,evidence_id)
     WHERE x.tenant_id=f.tenant_id AND x.evaluation_id=f.evaluation_id
       AND x.fact_id=f.fact_id AND v.origin_verified))
 FROM uc.clinical_facts WHERE tenant_id=t AND evaluation_id=e
$$;
REVOKE ALL ON FUNCTION p1_complete(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION p1_complete(uuid,uuid) TO uc_runtime,uc_auditor;

-- Freeze each layer on completion. Lock parent before writing children,
-- serializing phase transitions against concurrent writes.
CREATE FUNCTION guard_layer_insert() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, uc AS $$
DECLARE phase text;
BEGIN
 SELECT pipeline_status INTO phase FROM uc.evaluations
 WHERE tenant_id=NEW.tenant_id AND evaluation_id=NEW.evaluation_id FOR UPDATE;
 IF phase IS DISTINCT FROM TG_ARGV[0] THEN
   RAISE EXCEPTION 'layer not open for writes' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
DO $$
DECLARE tbl text;
BEGIN
 FOREACH tbl IN ARRAY ARRAY['clinical_facts','evidence_fragments','fact_evidence','criterion_results','criterion_facts']
 LOOP
   EXECUTE format('CREATE TRIGGER layer_insert_guard BEFORE INSERT ON uc.%I FOR EACH ROW EXECUTE FUNCTION uc.guard_layer_insert(%L)',
     tbl,CASE WHEN tbl IN ('criterion_results','criterion_facts') THEN 'p1_validado' ELSE 'p1_en_curso' END);
   EXECUTE format('CREATE TRIGGER layer_immutable BEFORE UPDATE OR DELETE ON uc.%I FOR EACH ROW EXECUTE FUNCTION uc.reject_history_change()',tbl);
 END LOOP;
END $$;
REVOKE ALL ON FUNCTION guard_layer_insert() FROM PUBLIC;

CREATE FUNCTION guard_certification() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, uc AS $$
DECLARE expected text;
BEGIN
 IF TG_OP='INSERT' THEN
   IF NEW.pipeline_status <> 'p1_en_curso' OR NEW.result IS NOT NULL THEN
     RAISE EXCEPTION 'evaluation must start in P1' USING ERRCODE='23514';
   END IF;
   RETURN NEW;
 END IF;
 IF (NEW.tenant_id,NEW.evaluation_id,NEW.run_id,NEW.note_id,NEW.study_version_id,NEW.engine_versions,NEW.input_fingerprint)
    IS DISTINCT FROM
    (OLD.tenant_id,OLD.evaluation_id,OLD.run_id,OLD.note_id,OLD.study_version_id,OLD.engine_versions,OLD.input_fingerprint)
 THEN RAISE EXCEPTION 'evaluation identity immutable' USING ERRCODE='23514'; END IF;
 IF NEW.pipeline_status=OLD.pipeline_status THEN
   IF (NEW.result,NEW.completed_at) IS DISTINCT FROM (OLD.result,OLD.completed_at) THEN
     RAISE EXCEPTION 'result requires transition' USING ERRCODE='23514';
   END IF;
   RETURN NEW;
 END IF;
 IF NEW.pipeline_status='error_tecnico' THEN
   IF (NEW.result,NEW.completed_at) IS DISTINCT FROM (OLD.result,OLD.completed_at) THEN
     RAISE EXCEPTION 'technical error cannot set result' USING ERRCODE='23514';
   END IF;
   RETURN NEW;
 END IF;
 IF NEW.pipeline_status='p1_validado' AND OLD.pipeline_status='p1_en_curso' THEN
   IF NOT uc.p1_complete(NEW.tenant_id,NEW.evaluation_id) THEN
     RAISE EXCEPTION 'incomplete P1 certification' USING ERRCODE='23514';
   END IF;
 ELSIF NEW.pipeline_status='p2_evaluado' AND OLD.pipeline_status='p1_validado' THEN
   IF NOT uc.p1_complete(NEW.tenant_id,NEW.evaluation_id) OR EXISTS (
     SELECT 1 FROM uc.study_criteria c
     LEFT JOIN uc.criterion_results r ON (r.tenant_id,r.study_version_id,r.criterion_id,r.evaluation_id)
       =(c.tenant_id,c.study_version_id,c.criterion_id,NEW.evaluation_id)
     WHERE c.tenant_id=NEW.tenant_id AND c.study_version_id=NEW.study_version_id
       AND (r.criterion_id IS NULL OR (c.kind='inclusion' AND r.status='no_aplica')
         OR NOT EXISTS (SELECT 1 FROM uc.criterion_facts x WHERE x.tenant_id=r.tenant_id
           AND x.evaluation_id=r.evaluation_id AND x.criterion_id=r.criterion_id))
   ) THEN RAISE EXCEPTION 'incomplete P2 criteria' USING ERRCODE='23514'; END IF;
   SELECT CASE WHEN bool_or((c.kind='inclusion' AND r.status='no_cumple') OR
                         (c.kind='exclusion' AND r.status='cumple')) THEN 'no_candidato'
               WHEN bool_or(r.status='sin_info') THEN 'revisar' ELSE 'candidato' END
   INTO expected FROM uc.criterion_results r JOIN uc.study_criteria c USING(tenant_id,study_version_id,criterion_id)
   WHERE r.tenant_id=NEW.tenant_id AND r.evaluation_id=NEW.evaluation_id;
   IF NEW.result IS DISTINCT FROM expected THEN
     RAISE EXCEPTION 'P2 result inconsistent with criteria' USING ERRCODE='23514';
   END IF;
 ELSIF NEW.pipeline_status='aviso_generado' AND OLD.pipeline_status='p2_evaluado'
       AND OLD.result='candidato' THEN
   IF NOT EXISTS (SELECT 1 FROM uc.medical_alerts WHERE tenant_id=NEW.tenant_id AND evaluation_id=NEW.evaluation_id)
   THEN RAISE EXCEPTION 'alert not persisted' USING ERRCODE='23514'; END IF;
 ELSE RAISE EXCEPTION 'invalid evaluation transition' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER certification_guard BEFORE INSERT OR UPDATE ON evaluations
FOR EACH ROW EXECUTE FUNCTION guard_certification();
REVOKE ALL ON FUNCTION guard_certification() FROM PUBLIC;
-- No silent backfill of previously certified incomplete rows.
DO $$ BEGIN
 IF EXISTS (SELECT 1 FROM uc.evaluations e WHERE
 (e.pipeline_status IN ('p1_validado','p2_evaluado','aviso_generado') OR e.result IS NOT NULL)
 AND NOT uc.p1_complete(e.tenant_id,e.evaluation_id))
 THEN RAISE EXCEPTION 'existing incomplete certification; reprocess before migration'; END IF;
END $$;
COMMIT;
