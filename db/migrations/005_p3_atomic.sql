BEGIN;
SET LOCAL search_path = uc, pg_catalog;

-- No historical origin may be inferred from a later evaluation. This prototype
-- has not been deployed. A populated database needs an explicit verified backfill.
ALTER TABLE clinical_notes ADD COLUMN run_id uuid NOT NULL;
ALTER TABLE clinical_notes ADD CONSTRAINT note_origin_run_fk
    FOREIGN KEY (tenant_id,run_id) REFERENCES execution_runs;
ALTER TABLE clinical_notes ADD CONSTRAINT one_note_per_ingress UNIQUE (tenant_id,run_id);

-- Machine-generated mutation events carry only explicit opaque keys and
-- controlled states. No row snapshots, note bodies, evidence or free text.
ALTER TABLE execution_journal
    ADD COLUMN entity_type text,
    ADD COLUMN entity_key jsonb,
    ADD COLUMN operation text,
    ADD COLUMN entity_state jsonb,
    ADD CONSTRAINT mutation_event_shape CHECK (
        (entity_type IS NULL AND entity_key IS NULL AND operation IS NULL AND entity_state IS NULL)
        OR (entity_type IS NOT NULL AND entity_key IS NOT NULL AND operation IS NOT NULL
            AND entity_state IS NOT NULL AND operation IN ('INSERT','UPDATE')
            AND jsonb_typeof(entity_key)='object' AND jsonb_typeof(entity_state)='object')
    );

-- Study configuration precedes patient ingress and must not invent a run.
-- This is a separate P3 stream scoped to the study version.
CREATE TABLE study_journal (
    tenant_id uuid NOT NULL,
    event_id uuid NOT NULL DEFAULT gen_random_uuid(),
    study_version_id uuid NOT NULL,
    criterion_id uuid,
    actor_id uuid NOT NULL REFERENCES actors,
    operation text NOT NULL CHECK (operation IN ('INSERT','UPDATE')),
    study_status text CHECK (study_status IN ('draft','published')),
    occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id,event_id),
    FOREIGN KEY (tenant_id,study_version_id) REFERENCES studies,
    FOREIGN KEY (tenant_id,study_version_id,criterion_id) REFERENCES study_criteria,
    CHECK ((criterion_id IS NULL) = (study_status IS NOT NULL))
);
ALTER TABLE study_journal ENABLE ROW LEVEL SECURITY;
ALTER TABLE study_journal FORCE ROW LEVEL SECURITY;
CREATE POLICY runtime_read ON study_journal FOR SELECT TO uc_runtime
    USING (uc.allowed_tenant(tenant_id,false));
CREATE POLICY auditor_read ON study_journal FOR SELECT TO uc_auditor
    USING (uc.allowed_tenant(tenant_id,true));
GRANT SELECT ON study_journal TO uc_runtime,uc_auditor;
CREATE TRIGGER study_journal_immutable BEFORE UPDATE OR DELETE ON study_journal
FOR EACH ROW EXECUTE FUNCTION reject_history_change();

-- Trigger owner is the trusted migration administrator (as in guard_alert).
-- Explicit tenant/actor verification, fixed queries, fixed search path,
-- no dynamic SQL or callable write API.
CREATE FUNCTION audit_clinical_write() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, uc AS $$
DECLARE rid uuid;
        eid uuid;
        keys jsonb;
        states jsonb := '{}'::jsonb;
        phase text;
        kind text;
BEGIN
    IF NOT coalesce(uc.allowed_tenant(NEW.tenant_id,false),false) THEN
        RAISE EXCEPTION 'audit context denied' USING ERRCODE='42501';
    END IF;
    CASE TG_TABLE_NAME
        WHEN 'clinical_notes' THEN
            rid := NEW.run_id;
            keys := jsonb_build_object('note_id',NEW.note_id);
            phase := 'privacy'; kind := 'nota_persistida';
        WHEN 'evaluations' THEN
            rid := NEW.run_id; eid := NEW.evaluation_id;
            keys := jsonb_build_object('evaluation_id',eid,'note_id',NEW.note_id,
                'study_version_id',NEW.study_version_id);
            states := jsonb_build_object('pipeline_status',NEW.pipeline_status,'result',NEW.result);
            IF TG_OP = 'UPDATE' THEN
                states := states || jsonb_build_object('previous_status',OLD.pipeline_status,
                    'previous_result',OLD.result);
            END IF;
            phase := CASE NEW.pipeline_status WHEN 'p2_evaluado' THEN 'p2'
                WHEN 'aviso_generado' THEN 'communication' WHEN 'error_tecnico' THEN 'technical' ELSE 'p1' END;
            kind := NEW.pipeline_status;
        WHEN 'clinical_facts' THEN
            eid := NEW.evaluation_id;
            keys := jsonb_build_object('fact_id',NEW.fact_id);
            states := jsonb_build_object('state',NEW.state);
            phase := 'p1'; kind := 'hecho_persistido';
        WHEN 'evidence_fragments' THEN
            eid := NEW.evaluation_id;
            keys := jsonb_build_object('evidence_id',NEW.evidence_id);
            phase := 'p1'; kind := 'evidencia_persistida';
        WHEN 'fact_evidence' THEN
            eid := NEW.evaluation_id;
            keys := jsonb_build_object('fact_id',NEW.fact_id,'evidence_id',NEW.evidence_id);
            phase := 'p1'; kind := 'hecho_evidencia_vinculados';
        WHEN 'criterion_results' THEN
            eid := NEW.evaluation_id;
            keys := jsonb_build_object('criterion_id',NEW.criterion_id,'study_version_id',NEW.study_version_id);
            states := jsonb_build_object('status',NEW.status);
            phase := 'p2'; kind := 'criterio_persistido';
        WHEN 'criterion_facts' THEN
            eid := NEW.evaluation_id;
            keys := jsonb_build_object('criterion_id',NEW.criterion_id,'fact_id',NEW.fact_id);
            phase := 'p2'; kind := 'criterio_hecho_vinculados';
        WHEN 'medical_alerts' THEN
            eid := NEW.evaluation_id;
            keys := jsonb_build_object('alert_id',NEW.alert_id);
            phase := 'communication'; kind := 'aviso_generado';
        WHEN 'alert_events' THEN
            SELECT a.evaluation_id INTO STRICT eid FROM uc.medical_alerts a
                WHERE a.tenant_id=NEW.tenant_id AND a.alert_id=NEW.alert_id;
            keys := jsonb_build_object('alert_id',NEW.alert_id,'alert_event_id',NEW.event_id);
            phase := 'medical'; kind := NEW.event_type;
        ELSE RAISE EXCEPTION 'unregistered audit table';
    END CASE;
    IF rid IS NULL THEN
        SELECT e.run_id INTO STRICT rid FROM uc.evaluations e
            WHERE e.tenant_id=NEW.tenant_id AND e.evaluation_id=eid;
    END IF;
    -- Ingress must already exist, even within the same transaction.
    IF NOT EXISTS (SELECT 1 FROM uc.execution_journal j
        WHERE j.tenant_id=NEW.tenant_id AND j.run_id=rid AND j.sequence=1) THEN
        RAISE EXCEPTION 'clinical write requires recorded ingress' USING ERRCODE='23514';
    END IF;
    INSERT INTO uc.execution_journal
        (tenant_id,run_id,idempotency_key,evaluation_id,actor_id,stage,event_type,
         entity_type,entity_key,operation,entity_state)
    VALUES (NEW.tenant_id,rid,gen_random_uuid(),eid,uc.current_actor(),phase,kind,
        TG_TABLE_NAME,keys,TG_OP,states);
    RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION audit_clinical_write() FROM PUBLIC;

DO $$
DECLARE tbl text;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['clinical_notes','evaluations','clinical_facts','evidence_fragments',
        'fact_evidence','criterion_results','criterion_facts','medical_alerts','alert_events']
    LOOP
        EXECUTE format('CREATE TRIGGER p3_write AFTER INSERT OR UPDATE ON uc.%I
            FOR EACH ROW EXECUTE FUNCTION uc.audit_clinical_write()',tbl);
    END LOOP;
END $$;

CREATE FUNCTION audit_study_write() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, uc AS $$
BEGIN
    IF NOT coalesce(uc.allowed_tenant(NEW.tenant_id,false),false) THEN
        RAISE EXCEPTION 'audit context denied' USING ERRCODE='42501';
    END IF;
    IF TG_TABLE_NAME='studies' THEN
        INSERT INTO uc.study_journal (tenant_id,study_version_id,actor_id,operation,study_status)
        VALUES (NEW.tenant_id,NEW.study_version_id,uc.current_actor(),TG_OP,NEW.status);
    ELSIF TG_TABLE_NAME='study_criteria' THEN
        INSERT INTO uc.study_journal (tenant_id,study_version_id,criterion_id,actor_id,operation)
        VALUES (NEW.tenant_id,NEW.study_version_id,NEW.criterion_id,uc.current_actor(),TG_OP);
    ELSE RAISE EXCEPTION 'unregistered study audit table';
    END IF;
    RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION audit_study_write() FROM PUBLIC;
CREATE TRIGGER p3_write AFTER INSERT OR UPDATE ON studies
FOR EACH ROW EXECUTE FUNCTION audit_study_write();
CREATE TRIGGER p3_write AFTER INSERT OR UPDATE ON study_criteria
FOR EACH ROW EXECUTE FUNCTION audit_study_write();

-- Runtime may log semantic events (ingress, privacy blocks, failures, costs)
-- but cannot manufacture the structured fields reserved for DB mutation events.
REVOKE INSERT ON execution_journal FROM uc_runtime;
GRANT INSERT (tenant_id,event_id,run_id,idempotency_key,evaluation_id,actor_id,
    stage,event_type,reason_code,versions,duration_ms,cost_usd)
    ON execution_journal TO uc_runtime;
CREATE INDEX study_journal_version_idx ON study_journal (tenant_id,study_version_id,occurred_at);
COMMIT;
