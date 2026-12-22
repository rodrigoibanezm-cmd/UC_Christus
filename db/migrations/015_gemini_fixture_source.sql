BEGIN;
SET LOCAL search_path = uc, pg_catalog;
ALTER TABLE clinical_facts DROP CONSTRAINT clinical_facts_source_check;
ALTER TABLE clinical_facts ADD CONSTRAINT clinical_facts_source_check
    CHECK (source IN ('deterministic','llm_selection','metadata','llm_extraction'));
-- A model extraction is valid only in the frozen synthetic fixture mode.
CREATE FUNCTION guard_fixture_extraction() RETURNS trigger LANGUAGE plpgsql
SET search_path = pg_catalog, uc AS $$
BEGIN
 IF NEW.source='llm_extraction' AND NOT EXISTS (
   SELECT 1 FROM uc.evaluations e JOIN uc.clinical_notes n USING(tenant_id,note_id)
   WHERE e.tenant_id=NEW.tenant_id AND e.evaluation_id=NEW.evaluation_id
   AND n.privacy_version='privacy-approved-fixture-1'
   AND e.input_fingerprint=encode(sha256(convert_to(n.redacted_text,'UTF8')),'hex')
   AND e.engine_versions->>'model'='gemini-3.8-flash'
   AND e.engine_versions->>'p1'='p1-gemini-fixture-v1')
 THEN RAISE EXCEPTION 'fixture extraction source mismatch' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER fixture_extraction_guard BEFORE INSERT ON clinical_facts
FOR EACH ROW EXECUTE FUNCTION guard_fixture_extraction();
REVOKE ALL ON FUNCTION guard_fixture_extraction() FROM PUBLIC;
COMMIT;
