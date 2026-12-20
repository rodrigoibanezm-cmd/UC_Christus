BEGIN;
SET LOCAL search_path=uc,pg_catalog;
ALTER TABLE clinical_notes ADD COLUMN raw_anchor text CHECK(raw_anchor ~ '^[0-9a-f]{64}$');
CREATE TABLE login_bindings (
 login_name name PRIMARY KEY,
 tenant_id uuid NOT NULL,
 actor_id uuid NOT NULL,
 role_code text NOT NULL,
 FOREIGN KEY(tenant_id,actor_id,role_code) REFERENCES tenant_memberships
);
REVOKE ALL ON login_bindings FROM PUBLIC;
CREATE FUNCTION authenticated_identity() RETURNS TABLE(tenant_id uuid,actor_id uuid,role_code text)
 LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,uc AS $$
 SELECT b.tenant_id,b.actor_id,b.role_code FROM uc.login_bindings b
 JOIN uc.tenant_memberships m USING(tenant_id,actor_id,role_code)
 JOIN uc.tenants t USING(tenant_id) JOIN uc.actors a USING(actor_id)
 WHERE b.login_name=session_user AND m.active AND t.active AND a.active
$$;
REVOKE ALL ON FUNCTION authenticated_identity() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION authenticated_identity() TO uc_runtime,uc_auditor;
CREATE OR REPLACE FUNCTION allowed_tenant(target uuid,audit_only boolean)
 RETURNS boolean LANGUAGE sql STABLE SECURITY INVOKER SET search_path=pg_catalog,uc AS $$
 SELECT target=uc.current_tenant()
 AND (EXISTS(SELECT 1 FROM pg_roles WHERE rolname=session_user AND rolsuper)
 OR EXISTS(SELECT 1 FROM uc.authenticated_identity() i WHERE i.tenant_id=target
 AND i.actor_id=uc.current_actor() AND (i.role_code='auditor')=audit_only))
 AND EXISTS(SELECT 1 FROM uc.tenants t WHERE t.tenant_id=target AND t.active)
 AND EXISTS(SELECT 1 FROM uc.actors a WHERE a.actor_id=uc.current_actor() AND a.active)
 AND EXISTS(SELECT 1 FROM uc.tenant_memberships m WHERE m.tenant_id=target AND m.actor_id=uc.current_actor()
 AND m.active AND ((audit_only AND m.role_code='auditor') OR (NOT audit_only AND m.role_code<>'auditor')))
$$;
ALTER TABLE access_journal ADD COLUMN outcome text NOT NULL DEFAULT 'allowed'
 CHECK(outcome IN ('allowed','denied'));
ALTER TABLE access_journal ADD CHECK(outcome='allowed' OR (run_id IS NULL AND evaluation_id IS NULL));
-- Lock before allocating the identity value; no later committed ID overtakes
-- an earlier uncommitted ID within the same tenant.
CREATE FUNCTION lock_access_stream(t uuid) RETURNS void LANGUAGE sql SET search_path=pg_catalog AS $$
 SELECT pg_advisory_xact_lock(hashtextextended(t::text,319))
$$;
REVOKE ALL ON FUNCTION lock_access_stream(uuid) FROM PUBLIC;
CREATE FUNCTION record_denied_access(op text,role_name text) RETURNS void
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,uc AS $$
DECLARE t uuid:=uc.current_tenant(); a uuid:=uc.current_actor();
BEGIN
 IF NOT coalesce(uc.allowed_tenant(t,role_name='auditor'),false)
 OR NOT EXISTS(SELECT 1 FROM uc.tenant_memberships WHERE tenant_id=t AND actor_id=a
 AND role_code=role_name AND active) THEN RETURN; END IF;
 IF NOT ((role_name='auditor' AND op IN ('get_evaluation','get_run_trace','list_evaluations','get_quality_summary'))
 OR (role_name='physician' AND op IN ('medical_list','medical_detail','medical_review'))
 OR (role_name='scientific' AND op='medical_review')) THEN RETURN; END IF;
 PERFORM uc.lock_access_stream(t);
 INSERT INTO uc.access_journal(tenant_id,actor_id,role_code,operation,outcome)
 VALUES(t,a,role_name,op,'denied');
END $$;
REVOKE ALL ON FUNCTION record_denied_access(text,text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION record_denied_access(text,text) TO uc_runtime,uc_auditor;
CREATE OR REPLACE FUNCTION record_access(op text,role_name text,rid uuid DEFAULT NULL,eid uuid DEFAULT NULL)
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
 PERFORM uc.lock_access_stream(t);
 INSERT INTO uc.access_journal(tenant_id,actor_id,role_code,operation,run_id,evaluation_id)
 VALUES(t,a,role_name,op,rid,eid);
END $$;

COMMIT;
