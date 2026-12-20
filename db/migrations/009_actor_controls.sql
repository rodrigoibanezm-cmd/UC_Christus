BEGIN;
SET LOCAL search_path=uc,pg_catalog;
-- Scientific configuration is distinct from ingestion.
CREATE FUNCTION guard_scientific_write() RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,uc AS $$
DECLARE t uuid;
BEGIN
 t:=CASE WHEN TG_OP='DELETE' THEN OLD.tenant_id ELSE NEW.tenant_id END;
 IF NOT coalesce(uc.allowed_tenant(t,false),false) OR NOT EXISTS(
 SELECT 1 FROM uc.tenant_memberships WHERE tenant_id=t AND actor_id=uc.current_actor()
 AND role_code='scientific' AND active)
 THEN RAISE EXCEPTION 'scientific role required' USING ERRCODE='42501'; END IF;
 IF TG_OP='DELETE' THEN RETURN OLD; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER z_scientific_guard BEFORE INSERT OR UPDATE OR DELETE ON studies
FOR EACH ROW EXECUTE FUNCTION guard_scientific_write();
CREATE TRIGGER z_scientific_guard BEFORE INSERT OR UPDATE OR DELETE ON study_criteria
FOR EACH ROW EXECUTE FUNCTION guard_scientific_write();
REVOKE ALL ON FUNCTION guard_scientific_write() FROM PUBLIC;

CREATE OR REPLACE FUNCTION guard_medical_transition() RETURNS trigger LANGUAGE plpgsql
SET search_path=pg_catalog,uc AS $$
DECLARE seen boolean; terminal boolean; rid uuid;
BEGIN
 SELECT e.run_id INTO rid FROM uc.medical_alerts a JOIN uc.evaluations e USING(tenant_id,evaluation_id)
 WHERE a.tenant_id=NEW.tenant_id AND a.alert_id=NEW.alert_id
 AND a.physician_actor_id=uc.current_actor() AND e.pipeline_status='aviso_generado';
 IF rid IS NULL THEN RAISE EXCEPTION 'medical recipient denied' USING ERRCODE='23514'; END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended(NEW.tenant_id::text||rid::text,0));
 SELECT coalesce(bool_or(event_type='visto'),false),
 coalesce(bool_or(event_type IN ('acepto_evaluar','descartado')),false)
 INTO seen,terminal FROM uc.alert_events WHERE tenant_id=NEW.tenant_id AND alert_id=NEW.alert_id;
 IF terminal OR (NEW.event_type='visto' AND seen) OR (NEW.event_type<>'visto' AND NOT seen)
 THEN RAISE EXCEPTION 'invalid medical transition' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;
COMMIT;
