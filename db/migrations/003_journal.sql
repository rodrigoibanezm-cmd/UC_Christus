BEGIN;
SET LOCAL search_path = uc, pg_catalog;
CREATE TABLE execution_journal (
    tenant_id uuid NOT NULL,
    event_id uuid NOT NULL DEFAULT gen_random_uuid(),
    run_id uuid NOT NULL,
    sequence bigint NOT NULL CHECK (sequence > 0),
    idempotency_key uuid NOT NULL,
    evaluation_id uuid,
    actor_id uuid NOT NULL REFERENCES actors,
    stage text NOT NULL CHECK (stage IN ('ingress','privacy','p1','p2','communication','medical','technical')),
    event_type text NOT NULL CHECK (event_type ~ '^[a-z0-9_]{1,64}$'),
    reason_code text CHECK (reason_code ~ '^[a-z0-9_]{1,64}$'),
    versions jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(versions) = 'object'),
    duration_ms bigint CHECK (duration_ms >= 0),
    cost_usd numeric(18,8) CHECK (cost_usd >= 0),
    occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id,event_id),
    UNIQUE (tenant_id,run_id,sequence),
    UNIQUE (tenant_id,run_id,idempotency_key),
    FOREIGN KEY (tenant_id,run_id) REFERENCES execution_runs,
    FOREIGN KEY (tenant_id,run_id,evaluation_id) REFERENCES evaluations (tenant_id,run_id,evaluation_id),
    CHECK ((sequence=1) = (stage='ingress' AND event_type='recibido'))
);
-- Unattributed security events never invent a tenant or store payloads.
CREATE TABLE security_events (
    event_id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    event_type text NOT NULL CHECK (event_type IN ('identity_rejected','tenant_unresolved')),
    occurred_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE FUNCTION assign_journal_sequence() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, uc AS $$
BEGIN
    IF NEW.actor_id IS DISTINCT FROM uc.current_actor() THEN
        RAISE EXCEPTION 'journal actor mismatch' USING ERRCODE='23514';
    END IF;
    -- Serialize append per run; collisions only serialize unrelated runs.
    PERFORM pg_advisory_xact_lock(hashtextextended(NEW.tenant_id::text || NEW.run_id::text,0));
    SELECT coalesce(max(sequence),0)+1 INTO NEW.sequence
        FROM uc.execution_journal WHERE tenant_id=NEW.tenant_id AND run_id=NEW.run_id;
    RETURN NEW;
END $$;
CREATE TRIGGER journal_sequence BEFORE INSERT ON execution_journal
FOR EACH ROW EXECUTE FUNCTION assign_journal_sequence();

CREATE FUNCTION require_ingress_event() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, uc AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM uc.execution_journal j
        WHERE j.tenant_id=NEW.tenant_id AND j.run_id=NEW.run_id
        AND j.sequence=1 AND j.actor_id=NEW.source_actor_id) THEN
        RAISE EXCEPTION 'run requires ingress event' USING ERRCODE='23514';
    END IF;
    RETURN NULL;
END $$;
CREATE CONSTRAINT TRIGGER run_requires_journal AFTER INSERT ON execution_runs
DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION require_ingress_event();

CREATE FUNCTION guard_run() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, uc AS $$
BEGIN
    IF NEW.source_actor_id IS DISTINCT FROM uc.current_actor() OR NOT EXISTS (
        SELECT 1 FROM uc.tenant_memberships m WHERE m.tenant_id=NEW.tenant_id
        AND m.actor_id=NEW.source_actor_id AND m.role_code=NEW.source_role AND m.active
    ) THEN RAISE EXCEPTION 'ingress actor not authorized' USING ERRCODE='23514'; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER run_guard BEFORE INSERT ON execution_runs FOR EACH ROW EXECUTE FUNCTION guard_run();

-- The initial run and journal row are atomic. A retry returns the same run,
-- not another ingress event. Caller must use a stable request UUID.
CREATE FUNCTION start_run(target uuid, request_key uuid, source_role_code text,
    prior_run uuid DEFAULT NULL) RETURNS uuid LANGUAGE plpgsql SECURITY INVOKER
SET search_path = pg_catalog, uc AS $$
DECLARE found_run uuid;
BEGIN
    IF NOT coalesce(uc.allowed_tenant(target,false),false) THEN
        RAISE EXCEPTION 'tenant denied' USING ERRCODE='42501';
    END IF;
    INSERT INTO uc.execution_runs (tenant_id,idempotency_key,source_actor_id,source_role,previous_run_id)
        VALUES (target,request_key,uc.current_actor(),source_role_code,prior_run)
        ON CONFLICT (tenant_id,idempotency_key) DO NOTHING RETURNING run_id INTO found_run;
    IF found_run IS NOT NULL THEN
        INSERT INTO uc.execution_journal (tenant_id,run_id,idempotency_key,actor_id,stage,event_type)
            VALUES (target,found_run,request_key,uc.current_actor(),'ingress','recibido');
    ELSE
        SELECT run_id INTO found_run FROM uc.execution_runs
        WHERE tenant_id=target AND idempotency_key=request_key
          AND source_actor_id=uc.current_actor() AND source_role=source_role_code
          AND previous_run_id IS NOT DISTINCT FROM prior_run;
        IF found_run IS NULL THEN RAISE EXCEPTION 'request key conflict' USING ERRCODE='23505'; END IF;
    END IF;
    RETURN found_run;
END $$;
REVOKE ALL ON FUNCTION start_run(uuid,uuid,text,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION start_run(uuid,uuid,text,uuid) TO uc_runtime;

-- P3 is append-only for all runtime roles; no mutation even if a grant is
-- accidentally added later. Migration administrators remain trusted.
CREATE FUNCTION reject_history_change() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog AS $$
BEGIN
    RAISE EXCEPTION 'immutable history' USING ERRCODE='23514';
END $$;
CREATE TRIGGER journal_immutable BEFORE UPDATE OR DELETE ON execution_journal
FOR EACH ROW EXECUTE FUNCTION reject_history_change();
CREATE TRIGGER alert_events_immutable BEFORE UPDATE OR DELETE ON alert_events
FOR EACH ROW EXECUTE FUNCTION reject_history_change();
CREATE TRIGGER runs_immutable BEFORE UPDATE OR DELETE ON execution_runs
FOR EACH ROW EXECUTE FUNCTION reject_history_change();
CREATE TRIGGER notes_immutable BEFORE UPDATE OR DELETE ON clinical_notes
FOR EACH ROW EXECUTE FUNCTION reject_history_change();

CREATE INDEX journal_evaluation_idx ON execution_journal (tenant_id,evaluation_id) WHERE evaluation_id IS NOT NULL;
CREATE INDEX evaluations_result_idx ON evaluations (tenant_id,study_version_id,result);
CREATE INDEX alerts_physician_idx ON medical_alerts (tenant_id,physician_actor_id,created_at);
COMMIT;
