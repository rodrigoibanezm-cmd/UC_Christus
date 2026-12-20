BEGIN;
SET LOCAL search_path=uc,pg_catalog;

-- Terminal clinical decisions cannot be relabeled as technical failures.
CREATE FUNCTION guard_terminal_evaluation() RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,uc AS $$
BEGIN
 IF OLD.pipeline_status IN ('p2_evaluado','aviso_generado','error_tecnico')
 AND NEW.pipeline_status IS DISTINCT FROM OLD.pipeline_status
 AND NOT (OLD.pipeline_status='p2_evaluado' AND NEW.pipeline_status='aviso_generado'
          AND OLD.result='candidato') THEN
   RAISE EXCEPTION 'terminal evaluation immutable' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER terminal_evaluation_guard BEFORE UPDATE ON evaluations
FOR EACH ROW EXECUTE FUNCTION guard_terminal_evaluation();

-- Validate field membership, not a duplicate clinical rule engine.
CREATE FUNCTION guard_criterion_fact_field() RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,uc AS $$
DECLARE code text; field text; allowed text[];
BEGIN
 SELECT c.criterion_code,f.field_code INTO code,field
 FROM uc.criterion_results r JOIN uc.study_criteria c USING(tenant_id,study_version_id,criterion_id)
 JOIN uc.clinical_facts f USING(tenant_id,evaluation_id)
 WHERE r.tenant_id=NEW.tenant_id AND r.evaluation_id=NEW.evaluation_id
 AND r.criterion_id=NEW.criterion_id AND f.fact_id=NEW.fact_id;
 allowed:=CASE code WHEN 'edad' THEN ARRAY['age']
 WHEN 'diagnostico' THEN ARRAY['diagnosis_type','diagnosis_date']
 WHEN 'hba1c' THEN ARRAY['hba1c'] WHEN 'embarazo' THEN ARRAY['sex','age','pregnancy']
 WHEN 'renal' THEN ARRAY['vfg'] WHEN 'insulina' THEN ARRAY['insulin_current']
 WHEN 'otro_estudio' THEN ARRAY['other_study'] ELSE ARRAY[]::text[] END;
 IF NOT coalesce(field=ANY(allowed),false) THEN
   RAISE EXCEPTION 'irrelevant criterion fact' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER criterion_fact_field_guard BEFORE INSERT ON criterion_facts
FOR EACH ROW EXECUTE FUNCTION guard_criterion_fact_field();

-- Deduplication scope: one alert per patient and published study version.
-- No historical alerts exist in the prototype. Require explicit review if
-- upgrading an environment that already has deliveries.
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM uc.medical_alerts) THEN
   RAISE EXCEPTION 'review existing alerts before communication migration';
 END IF;
END $$;
ALTER TABLE medical_alerts ADD COLUMN patient_code text NOT NULL CHECK(patient_code ~ '^PAC-[0-9]{3}$'),
 ADD COLUMN study_version_id uuid NOT NULL,
 ADD FOREIGN KEY(tenant_id,evaluation_id,study_version_id) REFERENCES evaluations(tenant_id,evaluation_id,study_version_id),
 ADD UNIQUE(tenant_id,patient_code,study_version_id);

-- Template accepts no free text. Only a validated PAC and fixed vocabulary.
CREATE FUNCTION alert_message(t uuid,e uuid) RETURNS text LANGUAGE sql STABLE
SET search_path=pg_catalog,uc AS $$
 SELECT n.patient_code || '. Posible candidato. Cumple: ' ||
 string_agg(CASE c.criterion_code WHEN 'edad' THEN 'edad'
 WHEN 'diagnostico' THEN 'diagnóstico y antigüedad' WHEN 'hba1c' THEN 'HbA1c' END,
 ', ' ORDER BY c.ordinal) ||
 '. Sin exclusiones detectadas. Faltantes: ninguno. Revisar evidencia y decidir si evaluar.'
 FROM uc.evaluations v JOIN uc.clinical_notes n USING(tenant_id,note_id)
 JOIN uc.criterion_results r USING(tenant_id,evaluation_id,study_version_id)
 JOIN uc.study_criteria c USING(tenant_id,study_version_id,criterion_id)
 WHERE v.tenant_id=t AND v.evaluation_id=e AND v.result='candidato'
 AND c.kind='inclusion' AND r.status='cumple'
 GROUP BY n.patient_code
 HAVING bool_and(c.criterion_code IN ('edad','diagnostico','hba1c'))
$$;
REVOKE ALL ON FUNCTION alert_message(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION alert_message(uuid,uuid) TO uc_runtime;

CREATE FUNCTION guard_delivery_contract() RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,uc AS $$
DECLARE p text; s uuid; phase text; actor uuid; role text;
BEGIN
 SELECT n.patient_code,e.study_version_id,e.pipeline_status,r.source_actor_id,r.source_role
 INTO p,s,phase,actor,role FROM uc.evaluations e
 JOIN uc.clinical_notes n USING(tenant_id,note_id)
 JOIN uc.execution_runs r ON (r.tenant_id,r.run_id)=(e.tenant_id,e.run_id)
 WHERE e.tenant_id=NEW.tenant_id AND e.evaluation_id=NEW.evaluation_id;
 IF phase IS DISTINCT FROM 'p2_evaluado' OR actor IS DISTINCT FROM uc.current_actor()
 OR NOT EXISTS(SELECT 1 FROM uc.tenant_memberships m WHERE m.tenant_id=NEW.tenant_id
 AND m.actor_id=actor AND m.role_code=role AND m.active)
 OR NEW.template_version IS DISTINCT FROM 'alert-est01-1.0.0'
 OR NEW.message IS DISTINCT FROM uc.alert_message(NEW.tenant_id,NEW.evaluation_id)
 THEN RAISE EXCEPTION 'delivery contract denied' USING ERRCODE='23514'; END IF;
 NEW.patient_code:=p; NEW.study_version_id:=s;
 RETURN NEW;
END $$;
CREATE TRIGGER delivery_contract_guard BEFORE INSERT ON medical_alerts
FOR EACH ROW EXECUTE FUNCTION guard_delivery_contract();
CREATE TRIGGER medical_alert_immutable BEFORE UPDATE OR DELETE ON medical_alerts
FOR EACH ROW EXECUTE FUNCTION reject_history_change();

-- Medical decisions are append-only, seen first, one terminal action.
CREATE UNIQUE INDEX alert_event_once ON alert_events(tenant_id,alert_id,event_type);
CREATE UNIQUE INDEX alert_terminal_once ON alert_events(tenant_id,alert_id)
 WHERE event_type IN ('acepto_evaluar','descartado');
CREATE FUNCTION guard_medical_transition() RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,uc AS $$
DECLARE seen boolean; terminal boolean; rid uuid;
BEGIN
 SELECT e.run_id INTO rid FROM uc.medical_alerts a JOIN uc.evaluations e USING(tenant_id,evaluation_id)
 WHERE a.tenant_id=NEW.tenant_id AND a.alert_id=NEW.alert_id
 AND a.physician_actor_id=uc.current_actor();
 IF rid IS NULL THEN RAISE EXCEPTION 'medical recipient denied' USING ERRCODE='23514'; END IF;
 -- Same lock order as communication and P3.
 PERFORM pg_advisory_xact_lock(hashtextextended(NEW.tenant_id::text||rid::text,0));
 SELECT coalesce(bool_or(event_type='visto'),false),
 coalesce(bool_or(event_type IN ('acepto_evaluar','descartado')),false)
 INTO seen,terminal FROM uc.alert_events WHERE tenant_id=NEW.tenant_id AND alert_id=NEW.alert_id;
 IF terminal OR (NEW.event_type='visto' AND seen) OR (NEW.event_type<>'visto' AND NOT seen)
 THEN RAISE EXCEPTION 'invalid medical transition' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER medical_transition_guard BEFORE INSERT ON alert_events
FOR EACH ROW EXECUTE FUNCTION guard_medical_transition();
REVOKE ALL ON FUNCTION guard_terminal_evaluation(),guard_criterion_fact_field(),
 guard_delivery_contract(),guard_medical_transition() FROM PUBLIC;
COMMIT;
