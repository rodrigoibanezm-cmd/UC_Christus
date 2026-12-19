BEGIN;
SET LOCAL search_path = uc, pg_catalog;

-- One run per admitted input/request, including privacy blocks before a note exists.
CREATE TABLE execution_runs (
    tenant_id uuid NOT NULL REFERENCES tenants,
    run_id uuid NOT NULL DEFAULT gen_random_uuid(),
    idempotency_key uuid NOT NULL,
    source_actor_id uuid NOT NULL,
    source_role text NOT NULL CHECK (source_role IN ('integration','worker')),
    previous_run_id uuid,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, run_id),
    UNIQUE (tenant_id, idempotency_key),
    FOREIGN KEY (tenant_id, source_actor_id, source_role)
        REFERENCES tenant_memberships,
    FOREIGN KEY (tenant_id, previous_run_id) REFERENCES execution_runs,
    CHECK (previous_run_id IS DISTINCT FROM run_id)
);
CREATE TABLE clinical_notes (
    tenant_id uuid NOT NULL REFERENCES tenants,
    note_id uuid NOT NULL DEFAULT gen_random_uuid(),
    source_note_code text NOT NULL CHECK (source_note_code ~ '^[A-Z0-9_-]{1,80}$'),
    revision integer NOT NULL CHECK (revision > 0),
    patient_code text NOT NULL CHECK (patient_code ~ '^PAC-[0-9]{3}$'),
    physician_actor_id uuid NOT NULL,
    physician_role text NOT NULL DEFAULT 'physician' CHECK (physician_role = 'physician'),
    identifier_type text NOT NULL,
    biological_sex_code text NOT NULL,
    redacted_text text NOT NULL CHECK (length(redacted_text) > 0),
    privacy_version text NOT NULL CHECK (length(privacy_version) > 0),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, note_id),
    UNIQUE (tenant_id, source_note_code, revision),
    FOREIGN KEY (tenant_id, physician_actor_id, physician_role)
        REFERENCES tenant_memberships
);
CREATE TABLE studies (
    tenant_id uuid NOT NULL REFERENCES tenants,
    study_version_id uuid NOT NULL DEFAULT gen_random_uuid(),
    study_code text NOT NULL,
    version integer NOT NULL CHECK (version > 0),
    reference_date date NOT NULL,
    status text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','published')),
    published_at timestamptz,
    PRIMARY KEY (tenant_id, study_version_id),
    UNIQUE (tenant_id, study_code, version),
    CHECK ((status = 'published') = (published_at IS NOT NULL))
);
CREATE TABLE study_criteria (
    tenant_id uuid NOT NULL,
    study_version_id uuid NOT NULL,
    criterion_id uuid NOT NULL DEFAULT gen_random_uuid(),
    criterion_code text NOT NULL,
    kind text NOT NULL CHECK (kind IN ('inclusion','exclusion')),
    rule_type text NOT NULL,
    parameters jsonb NOT NULL CHECK (jsonb_typeof(parameters) = 'object'),
    ordinal integer NOT NULL CHECK (ordinal > 0),
    PRIMARY KEY (tenant_id, study_version_id, criterion_id),
    UNIQUE (tenant_id, study_version_id, criterion_code),
    UNIQUE (tenant_id, study_version_id, ordinal),
    FOREIGN KEY (tenant_id, study_version_id) REFERENCES studies
);

CREATE TABLE evaluations (
    tenant_id uuid NOT NULL,
    evaluation_id uuid NOT NULL DEFAULT gen_random_uuid(),
    run_id uuid NOT NULL,
    note_id uuid NOT NULL,
    study_version_id uuid NOT NULL,
    pipeline_status text NOT NULL DEFAULT 'p1_en_curso' CHECK (pipeline_status IN
        ('p1_en_curso','p1_validado','p2_evaluado','aviso_generado','error_tecnico')),
    result text CHECK (result IN ('candidato','no_candidato','revisar')),
    engine_versions jsonb NOT NULL CHECK (jsonb_typeof(engine_versions) = 'object'),
    input_fingerprint text NOT NULL CHECK (input_fingerprint ~ '^[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    completed_at timestamptz,
    PRIMARY KEY (tenant_id, evaluation_id),
    UNIQUE (tenant_id, run_id),
    UNIQUE (tenant_id, evaluation_id, study_version_id),
    UNIQUE (tenant_id, run_id, evaluation_id),
    FOREIGN KEY (tenant_id, run_id) REFERENCES execution_runs,
    FOREIGN KEY (tenant_id, note_id) REFERENCES clinical_notes,
    FOREIGN KEY (tenant_id, study_version_id) REFERENCES studies,
    CHECK (pipeline_status = 'error_tecnico' OR
        ((pipeline_status IN ('p2_evaluado','aviso_generado')) = (result IS NOT NULL))),
    CHECK ((result IS NULL) = (completed_at IS NULL))
);
CREATE TABLE clinical_facts (
    tenant_id uuid NOT NULL,
    evaluation_id uuid NOT NULL,
    fact_id uuid NOT NULL DEFAULT gen_random_uuid(),
    field_code text NOT NULL,
    state text NOT NULL CHECK (state IN ('accepted','missing','conflicting')),
    normalized_value jsonb,
    unit text,
    source text NOT NULL CHECK (source IN ('deterministic','llm_selection','metadata')),
    choice_audit jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(choice_audit) = 'object'),
    PRIMARY KEY (tenant_id, evaluation_id, fact_id),
    UNIQUE (tenant_id, evaluation_id, field_code),
    FOREIGN KEY (tenant_id, evaluation_id) REFERENCES evaluations,
    CHECK ((state = 'accepted') = (normalized_value IS NOT NULL AND normalized_value <> 'null'::jsonb))
);
CREATE TABLE evidence_fragments (
    tenant_id uuid NOT NULL,
    evaluation_id uuid NOT NULL,
    evidence_id uuid NOT NULL DEFAULT gen_random_uuid(),
    start_offset integer NOT NULL CHECK (start_offset >= 0),
    end_offset integer NOT NULL,
    literal_text text NOT NULL CHECK (length(literal_text) > 0),
    origin_verified boolean NOT NULL CHECK (origin_verified),
    PRIMARY KEY (tenant_id, evaluation_id, evidence_id),
    FOREIGN KEY (tenant_id, evaluation_id) REFERENCES evaluations,
    CHECK (end_offset > start_offset AND end_offset - start_offset = char_length(literal_text))
);
CREATE TABLE fact_evidence (
    tenant_id uuid NOT NULL,
    evaluation_id uuid NOT NULL,
    fact_id uuid NOT NULL,
    evidence_id uuid NOT NULL,
    PRIMARY KEY (tenant_id, evaluation_id, fact_id, evidence_id),
    FOREIGN KEY (tenant_id, evaluation_id, fact_id) REFERENCES clinical_facts,
    FOREIGN KEY (tenant_id, evaluation_id, evidence_id) REFERENCES evidence_fragments
);
CREATE TABLE criterion_results (
    tenant_id uuid NOT NULL,
    evaluation_id uuid NOT NULL,
    study_version_id uuid NOT NULL,
    criterion_id uuid NOT NULL,
    status text NOT NULL CHECK (status IN ('cumple','no_cumple','sin_info','no_aplica')),
    reason_code text NOT NULL CHECK (reason_code ~ '^[a-z0-9_]{1,64}$'),
    PRIMARY KEY (tenant_id, evaluation_id, criterion_id),
    FOREIGN KEY (tenant_id, evaluation_id, study_version_id)
        REFERENCES evaluations (tenant_id, evaluation_id, study_version_id),
    FOREIGN KEY (tenant_id, study_version_id, criterion_id) REFERENCES study_criteria
);
CREATE TABLE criterion_facts (
    tenant_id uuid NOT NULL,
    evaluation_id uuid NOT NULL,
    criterion_id uuid NOT NULL,
    fact_id uuid NOT NULL,
    PRIMARY KEY (tenant_id, evaluation_id, criterion_id, fact_id),
    FOREIGN KEY (tenant_id, evaluation_id, criterion_id) REFERENCES criterion_results,
    FOREIGN KEY (tenant_id, evaluation_id, fact_id) REFERENCES clinical_facts
);
CREATE TABLE medical_alerts (
    tenant_id uuid NOT NULL,
    alert_id uuid NOT NULL DEFAULT gen_random_uuid(),
    evaluation_id uuid NOT NULL,
    source_tenant_id uuid NOT NULL,
    destination_tenant_id uuid NOT NULL,
    physician_actor_id uuid NOT NULL,
    physician_role text NOT NULL DEFAULT 'physician' CHECK (physician_role = 'physician'),
    message text NOT NULL CHECK (length(btrim(message)) > 0
        AND cardinality(regexp_split_to_array(btrim(message), '\s+')) <= 60),
    template_version text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, alert_id),
    UNIQUE (tenant_id, evaluation_id),
    UNIQUE (tenant_id, alert_id, physician_actor_id),
    FOREIGN KEY (tenant_id, evaluation_id) REFERENCES evaluations,
    FOREIGN KEY (destination_tenant_id, physician_actor_id, physician_role)
        REFERENCES tenant_memberships,
    CHECK (source_tenant_id = tenant_id AND destination_tenant_id = tenant_id)
);
CREATE TABLE alert_events (
    tenant_id uuid NOT NULL,
    event_id uuid NOT NULL DEFAULT gen_random_uuid(),
    alert_id uuid NOT NULL,
    actor_id uuid NOT NULL,
    event_type text NOT NULL CHECK (event_type IN ('visto','acepto_evaluar','descartado')),
    idempotency_key uuid NOT NULL,
    occurred_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    PRIMARY KEY (tenant_id, event_id),
    UNIQUE (tenant_id, alert_id, idempotency_key),
    FOREIGN KEY (tenant_id, alert_id, actor_id)
        REFERENCES medical_alerts (tenant_id, alert_id, physician_actor_id)
);

-- Published versions are immutable. Lock parent on criterion changes to
-- serialize publication against concurrent edits.
CREATE FUNCTION guard_study() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, uc AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        IF NEW.status <> 'draft' THEN RAISE EXCEPTION 'insert draft first' USING ERRCODE='23514'; END IF;
        RETURN NEW;
    END IF;
    IF OLD.status = 'published' THEN RAISE EXCEPTION 'published study immutable' USING ERRCODE='23514'; END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    IF NEW.status = 'published' AND NOT EXISTS (
        SELECT 1 FROM uc.study_criteria c WHERE c.tenant_id=OLD.tenant_id
        AND c.study_version_id=OLD.study_version_id
    ) THEN RAISE EXCEPTION 'study without criteria' USING ERRCODE='23514'; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER study_guard BEFORE INSERT OR UPDATE OR DELETE ON studies
FOR EACH ROW EXECUTE FUNCTION guard_study();

CREATE FUNCTION guard_criterion() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, uc AS $$
DECLARE parent_status text;
BEGIN
    IF TG_OP = 'UPDATE' AND (NEW.tenant_id,NEW.study_version_id,NEW.criterion_id)
        IS DISTINCT FROM (OLD.tenant_id,OLD.study_version_id,OLD.criterion_id)
    THEN RAISE EXCEPTION 'criterion identity immutable' USING ERRCODE='23514'; END IF;
    IF TG_OP = 'DELETE' THEN
        SELECT status INTO parent_status FROM uc.studies
        WHERE tenant_id=OLD.tenant_id AND study_version_id=OLD.study_version_id FOR UPDATE;
    ELSE
        SELECT status INTO parent_status FROM uc.studies
        WHERE tenant_id=NEW.tenant_id AND study_version_id=NEW.study_version_id FOR UPDATE;
    END IF;
    IF parent_status IS DISTINCT FROM 'draft' THEN
        RAISE EXCEPTION 'criteria require draft study' USING ERRCODE='23514';
    END IF;
    IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER criterion_guard BEFORE INSERT OR UPDATE OR DELETE ON study_criteria
FOR EACH ROW EXECUTE FUNCTION guard_criterion();

CREATE FUNCTION guard_evaluation() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, uc AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM uc.studies s WHERE s.tenant_id=NEW.tenant_id
        AND s.study_version_id=NEW.study_version_id AND s.status='published') THEN
        RAISE EXCEPTION 'evaluation requires published study' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER evaluation_guard BEFORE INSERT ON evaluations
FOR EACH ROW EXECUTE FUNCTION guard_evaluation();
CREATE FUNCTION guard_evaluation_update() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog AS $guard$
BEGIN
    IF OLD.result IS NOT NULL AND (NEW.result,NEW.completed_at) IS DISTINCT FROM (OLD.result,OLD.completed_at) THEN
        RAISE EXCEPTION 'computed result immutable; reprocess in a new run' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $guard$;
CREATE TRIGGER evaluation_result_guard BEFORE UPDATE ON evaluations
FOR EACH ROW EXECUTE FUNCTION guard_evaluation_update();

-- Literal against the redacted note; original literal and privacy are checked locally.
CREATE FUNCTION guard_evidence() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, uc AS $$
DECLARE expected text;
BEGIN
    SELECT substring(n.redacted_text FROM NEW.start_offset+1 FOR NEW.end_offset-NEW.start_offset)
    INTO expected FROM uc.evaluations e JOIN uc.clinical_notes n USING (tenant_id,note_id)
    WHERE e.tenant_id=NEW.tenant_id AND e.evaluation_id=NEW.evaluation_id;
    IF expected IS DISTINCT FROM NEW.literal_text THEN
        RAISE EXCEPTION 'evidence mismatch' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER evidence_guard BEFORE INSERT ON evidence_fragments
FOR EACH ROW EXECUTE FUNCTION guard_evidence();

-- Delivery checks note's assigned physician and active membership. Security
-- definer is limited to this fixed query; no caller-supplied SQL.
CREATE FUNCTION guard_alert() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, uc AS $$
BEGIN
    IF NOT coalesce(uc.allowed_tenant(NEW.tenant_id,false),false) OR
        NEW.source_tenant_id <> NEW.tenant_id OR NEW.destination_tenant_id <> NEW.tenant_id THEN
        RAISE EXCEPTION 'delivery tenant denied' USING ERRCODE='23514';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM uc.evaluations e JOIN uc.clinical_notes n USING (tenant_id,note_id)
        JOIN uc.tenant_memberships m ON m.tenant_id=n.tenant_id AND m.actor_id=n.physician_actor_id
        JOIN uc.actors a ON a.actor_id=m.actor_id
        WHERE e.tenant_id=NEW.tenant_id AND e.evaluation_id=NEW.evaluation_id
          AND e.result='candidato' AND n.physician_actor_id=NEW.physician_actor_id
          AND m.role_code='physician' AND m.active AND a.active
    ) THEN RAISE EXCEPTION 'recipient or evaluation not authorized' USING ERRCODE='23514'; END IF;
    RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION guard_alert() FROM PUBLIC;
CREATE TRIGGER alert_guard BEFORE INSERT ON medical_alerts
FOR EACH ROW EXECUTE FUNCTION guard_alert();

CREATE FUNCTION guard_alert_event() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, uc AS $$
BEGIN
    IF NEW.actor_id IS DISTINCT FROM uc.current_actor() OR NOT EXISTS (
        SELECT 1 FROM uc.tenant_memberships m WHERE m.tenant_id=NEW.tenant_id
        AND m.actor_id=NEW.actor_id AND m.role_code='physician' AND m.active
    ) THEN RAISE EXCEPTION 'physician action not authorized' USING ERRCODE='23514'; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER alert_event_guard BEFORE INSERT ON alert_events
FOR EACH ROW EXECUTE FUNCTION guard_alert_event();
COMMIT;
