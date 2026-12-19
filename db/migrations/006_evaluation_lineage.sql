BEGIN;
SET LOCAL search_path = uc, pg_catalog;
-- A new evaluation uses its own admitted note, or explicitly re-evaluates
-- the exact immutable note of a prior evaluation under the same origin actor.
CREATE FUNCTION guard_evaluation_lineage() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, uc AS $$
DECLARE origin uuid; prior uuid; actor uuid; origin_actor uuid;
BEGIN
    SELECT n.run_id,r.source_actor_id INTO origin,origin_actor
      FROM uc.clinical_notes n JOIN uc.execution_runs r USING (tenant_id,run_id)
      WHERE n.tenant_id=NEW.tenant_id AND n.note_id=NEW.note_id;
    IF NOT FOUND THEN RETURN NEW; END IF; -- composite FK rejects missing note
    SELECT previous_run_id,source_actor_id INTO prior,actor FROM uc.execution_runs
      WHERE tenant_id=NEW.tenant_id AND run_id=NEW.run_id;
    IF actor IS DISTINCT FROM uc.current_actor() OR actor IS DISTINCT FROM origin_actor THEN
        RAISE EXCEPTION 'evaluation origin actor mismatch' USING ERRCODE='23514';
    END IF;
    IF origin=NEW.run_id THEN RETURN NEW; END IF;
    IF prior IS NULL OR EXISTS (SELECT 1 FROM uc.clinical_notes
        WHERE tenant_id=NEW.tenant_id AND run_id=NEW.run_id)
        OR NOT EXISTS (SELECT 1 FROM uc.evaluations
            WHERE tenant_id=NEW.tenant_id AND run_id=prior AND note_id=NEW.note_id
            AND pipeline_status <> 'p1_en_curso') THEN
        RAISE EXCEPTION 'evaluation lineage mismatch' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER evaluation_lineage_guard BEFORE INSERT ON evaluations
FOR EACH ROW EXECUTE FUNCTION guard_evaluation_lineage();
REVOKE ALL ON FUNCTION guard_evaluation_lineage() FROM PUBLIC;
COMMIT;
