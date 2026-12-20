BEGIN;
SET LOCAL search_path = uc, pg_catalog;
-- Metadata is a separate source, not a fabricated textual citation.
ALTER TABLE clinical_facts ADD CONSTRAINT p1_metadata_shape CHECK (
 source <> 'metadata' OR (field_code='sex' AND state='accepted' AND
 choice_audit='{"reason":"structured_sex_code","field":"biological_sex_code"}'::jsonb));
CREATE FUNCTION guard_metadata_fact() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, uc AS $$
BEGIN
 IF NEW.source='metadata' AND NOT EXISTS (
   SELECT 1 FROM uc.evaluations e JOIN uc.clinical_notes n USING(tenant_id,note_id)
   WHERE e.tenant_id=NEW.tenant_id AND e.evaluation_id=NEW.evaluation_id
   AND n.biological_sex_code IN ('1','2')
   AND NEW.normalized_value=to_jsonb(n.biological_sex_code))
 THEN RAISE EXCEPTION 'metadata source mismatch' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER metadata_fact_guard BEFORE INSERT ON clinical_facts
FOR EACH ROW EXECUTE FUNCTION guard_metadata_fact();
REVOKE ALL ON FUNCTION guard_metadata_fact() FROM PUBLIC;
CREATE OR REPLACE FUNCTION p1_complete(t uuid,e uuid) RETURNS boolean LANGUAGE sql STABLE
SET search_path = pg_catalog, uc AS $$
 SELECT count(*)=9 AND NOT EXISTS (
   SELECT 1 FROM uc.clinical_facts f WHERE f.tenant_id=t AND f.evaluation_id=e
   AND f.state IN ('accepted','conflicting') AND f.source <> 'metadata' AND NOT EXISTS (
     SELECT 1 FROM uc.fact_evidence x JOIN uc.evidence_fragments v
       USING(tenant_id,evaluation_id,evidence_id)
     WHERE x.tenant_id=f.tenant_id AND x.evaluation_id=f.evaluation_id
       AND x.fact_id=f.fact_id AND v.origin_verified))
 FROM uc.clinical_facts WHERE tenant_id=t AND evaluation_id=e
$$;
COMMIT;
