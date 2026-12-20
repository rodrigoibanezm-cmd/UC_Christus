BEGIN;
SET LOCAL search_path=uc,pg_catalog;
-- Preserve history; a different assigned physician may receive a new alert.
ALTER TABLE medical_alerts DROP CONSTRAINT medical_alerts_tenant_id_patient_code_study_version_id_key;
ALTER TABLE medical_alerts ADD CONSTRAINT alert_patient_study_physician_unique
 UNIQUE(tenant_id,patient_code,study_version_id,physician_actor_id);

-- Both directions are checked at commit, allowing the existing service to
-- insert the alert and update the evaluation in the same transaction.
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM evaluations e LEFT JOIN medical_alerts a USING(tenant_id,evaluation_id)
 WHERE (e.pipeline_status='aviso_generado') IS DISTINCT FROM (a.alert_id IS NOT NULL))
 THEN RAISE EXCEPTION 'review inconsistent historical alerts before migration'; END IF;
END $$;
CREATE FUNCTION require_alert_state() RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,uc AS $$
DECLARE phase text; present boolean;
BEGIN
 SELECT e.pipeline_status,EXISTS(SELECT 1 FROM uc.medical_alerts a
 WHERE a.tenant_id=e.tenant_id AND a.evaluation_id=e.evaluation_id)
 INTO phase,present FROM uc.evaluations e
 WHERE e.tenant_id=NEW.tenant_id AND e.evaluation_id=NEW.evaluation_id;
 IF phase IS NULL OR (phase='aviso_generado') IS DISTINCT FROM present THEN
 RAISE EXCEPTION 'alert and evaluation state must commit together' USING ERRCODE='23514';
 END IF;
 RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER alert_requires_state AFTER INSERT ON medical_alerts
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION require_alert_state();
CREATE CONSTRAINT TRIGGER state_requires_alert AFTER INSERT OR UPDATE ON evaluations
 DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION require_alert_state();
REVOKE ALL ON FUNCTION require_alert_state() FROM PUBLIC;

-- P3 access stream: tenant-wide queries do not invent a clinical run.
CREATE TABLE access_journal (
 tenant_id uuid NOT NULL REFERENCES tenants,
 access_id bigint GENERATED ALWAYS AS IDENTITY,
 actor_id uuid NOT NULL REFERENCES actors,
 role_code text NOT NULL CHECK(role_code IN ('physician','scientific','auditor')),
 operation text NOT NULL CHECK(operation IN ('medical_detail','medical_review',
 'medical_list','get_evaluation','get_run_trace','list_evaluations','get_quality_summary')),
 run_id uuid,
 evaluation_id uuid,
 occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(tenant_id,access_id),
 FOREIGN KEY(tenant_id,run_id) REFERENCES execution_runs,
 FOREIGN KEY(tenant_id,run_id,evaluation_id) REFERENCES evaluations(tenant_id,run_id,evaluation_id),
 CHECK(evaluation_id IS NULL OR run_id IS NOT NULL)
);
ALTER TABLE access_journal ENABLE ROW LEVEL SECURITY;
ALTER TABLE access_journal FORCE ROW LEVEL SECURITY;
CREATE POLICY access_auditor_read ON access_journal FOR SELECT TO uc_auditor
 USING(uc.allowed_tenant(tenant_id,true));
GRANT SELECT ON access_journal TO uc_auditor;
CREATE INDEX access_run_idx ON access_journal(tenant_id,run_id,access_id);
CREATE TRIGGER access_immutable BEFORE UPDATE OR DELETE ON access_journal
 FOR EACH ROW EXECUTE FUNCTION reject_history_change();

-- Only this narrow append function is callable. No arbitrary log content,
-- direct INSERT grant or clinical mutation for the auditor.
CREATE FUNCTION record_access(op text,role_name text,rid uuid DEFAULT NULL,eid uuid DEFAULT NULL)
 RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,uc AS $$
DECLARE t uuid:=uc.current_tenant(); a uuid:=uc.current_actor();
BEGIN
 IF NOT coalesce(uc.allowed_tenant(t,role_name='auditor'),false)
 OR NOT EXISTS(SELECT 1 FROM uc.tenant_memberships m WHERE m.tenant_id=t
 AND m.actor_id=a AND m.role_code=role_name AND m.active)
 THEN RAISE EXCEPTION 'access audit denied' USING ERRCODE='42501'; END IF;
 IF role_name='auditor' THEN
   IF NOT ((op='get_evaluation' AND rid IS NOT NULL AND eid IS NOT NULL)
     OR (op='get_run_trace' AND rid IS NOT NULL AND eid IS NULL)
     OR (op IN ('list_evaluations','get_quality_summary') AND rid IS NULL AND eid IS NULL))
   THEN RAISE EXCEPTION 'invalid audit operation' USING ERRCODE='42501'; END IF;
 ELSIF role_name IN ('physician','scientific') THEN
   IF op='medical_list' AND role_name='physician' AND rid IS NULL AND eid IS NULL THEN
     NULL;
   ELSIF op IN ('medical_detail','medical_review') AND rid IS NOT NULL AND eid IS NOT NULL
     AND (op='medical_review' OR role_name='physician')
     AND EXISTS(SELECT 1 FROM uc.evaluations e JOIN uc.clinical_notes n USING(tenant_id,note_id)
       WHERE e.tenant_id=t AND e.run_id=rid AND e.evaluation_id=eid
       AND (role_name='scientific' OR n.physician_actor_id=a)
       AND e.pipeline_status IN ('p2_evaluado','aviso_generado')) THEN
     NULL;
   ELSE RAISE EXCEPTION 'invalid clinical access' USING ERRCODE='42501'; END IF;
 ELSE RAISE EXCEPTION 'invalid access role' USING ERRCODE='42501'; END IF;
 INSERT INTO uc.access_journal(tenant_id,actor_id,role_code,operation,run_id,evaluation_id)
 VALUES(t,a,role_name,op,rid,eid);
END $$;
REVOKE ALL ON FUNCTION record_access(text,text,uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION record_access(text,text,uuid,uuid) TO uc_runtime,uc_auditor;
COMMIT;
