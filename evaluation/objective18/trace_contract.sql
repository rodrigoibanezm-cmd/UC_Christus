\set ON_ERROR_STOP on
-- No real patient content. Exercise the actual database contract after migrations.
DO $$
DECLARE
    v jsonb := '{"field":"other_study","value":null,"validation":"evidence_only","foundation":"not_requested","evidence_refs":[[1,24]]}'::jsonb;
BEGIN
    IF NOT uc.valid_p1_trace(v) THEN RAISE EXCEPTION 'valid evidence rejected'; END IF;
    IF uc.valid_p1_trace(v || '{"value":{"status":"none_reported"}}'::jsonb) THEN
        RAISE EXCEPTION 'classification smuggled into evidence';
    END IF;
    IF uc.valid_p1_trace(v || '{"evidence_refs":[]}'::jsonb) THEN
        RAISE EXCEPTION 'empty evidence permitted';
    END IF;
    IF uc.valid_p1_trace(v || '{"foundation":"explicit_negation"}'::jsonb) THEN
        RAISE EXCEPTION 'foundation permitted';
    END IF;
    IF uc.valid_p1_trace(v || '{"raw":"patient"}'::jsonb) THEN
        RAISE EXCEPTION 'raw text permitted';
    END IF;
END $$;
