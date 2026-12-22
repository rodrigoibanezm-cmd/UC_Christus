BEGIN;
SET LOCAL search_path = uc, pg_catalog;
-- The original trace requires a typed value for proposals. This additional
-- diagnostic state stores verified quote offsets without clinical interpretation.
-- Existing typed proposals, failures, RLS and immutable journal are unchanged.
CREATE OR REPLACE FUNCTION valid_p1_trace(payload jsonb) RETURNS boolean
LANGUAGE plpgsql IMMUTABLE SET search_path = pg_catalog AS $$
DECLARE
    v jsonb;
    ref jsonb;
    status text;
BEGIN
    IF jsonb_typeof(payload) IS DISTINCT FROM 'object'
       OR NOT (payload ?& ARRAY['field','value','validation','foundation','evidence_refs'])
       OR payload - ARRAY['field','value','validation','foundation','evidence_refs'] <> '{}'::jsonb
       OR payload->>'field' IS DISTINCT FROM 'other_study'
       OR NOT coalesce(payload->>'validation' IN ('pending','proposed','missing','rejected','evidence_only'),false)
       OR NOT coalesce(payload->>'foundation' IN ('not_requested','direct_assertion','explicit_negation',
             'no_evidence','uncertain','conflicting'),false)
       OR jsonb_typeof(payload->'evidence_refs') IS DISTINCT FROM 'array'
       OR jsonb_array_length(payload->'evidence_refs') > 4 THEN
        RETURN false;
    END IF;
    v := payload->'value';
    IF payload->>'validation' NOT IN ('proposed','evidence_only') THEN
        RETURN v = 'null'::jsonb AND payload->'evidence_refs' = '[]'::jsonb;
    END IF;
    IF payload->>'validation' = 'evidence_only' THEN
        IF v <> 'null'::jsonb OR payload->>'foundation' IS DISTINCT FROM 'not_requested'
           OR jsonb_array_length(payload->'evidence_refs') = 0 THEN RETURN false; END IF;
    ELSE
        IF jsonb_typeof(v) IS DISTINCT FROM 'object'
           OR jsonb_array_length(payload->'evidence_refs') = 0 THEN RETURN false; END IF;
        status := v->>'status';
    IF status IN ('current','none_reported') THEN
        IF v <> jsonb_build_object('status',status) THEN RETURN false; END IF;
    ELSIF status = 'ended' THEN
        IF v - ARRAY['status','end'] <> '{}'::jsonb
           OR jsonb_typeof(v->'end') IS DISTINCT FROM 'object'
           OR NOT coalesce((v->'end'->>'year') ~ '^[0-9]{1,4}$',false)
           OR (v->'end'->>'year')::integer NOT BETWEEN 1 AND 9999
           OR jsonb_typeof(v->'end'->'year') IS DISTINCT FROM 'number' THEN RETURN false; END IF;
        IF v->'end'->>'precision' = 'year' THEN
            IF (v->'end') - ARRAY['year','precision'] <> '{}'::jsonb THEN RETURN false; END IF;
        ELSIF v->'end'->>'precision' = 'month' THEN
            IF (v->'end') - ARRAY['year','month','precision'] <> '{}'::jsonb
               OR NOT coalesce((v->'end'->>'month') ~ '^[0-9]{1,2}$',false)
               OR (v->'end'->>'month')::integer NOT BETWEEN 1 AND 12
               OR jsonb_typeof(v->'end'->'month') IS DISTINCT FROM 'number' THEN RETURN false; END IF;
        ELSE RETURN false;
        END IF;
    ELSE RETURN false;
        END IF;
    END IF;
    FOR ref IN SELECT jsonb_array_elements(payload->'evidence_refs') LOOP
        IF jsonb_typeof(ref) IS DISTINCT FROM 'array' OR jsonb_array_length(ref) <> 2
           OR jsonb_typeof(ref->0) IS DISTINCT FROM 'number' OR jsonb_typeof(ref->1) IS DISTINCT FROM 'number'
           OR NOT coalesce((ref->>0) ~ '^[0-9]{1,5}$',false)
           OR NOT coalesce((ref->>1) ~ '^[0-9]{1,5}$',false) THEN RETURN false; END IF;
        IF (ref->>0)::integer >= (ref->>1)::integer OR (ref->>1)::integer > 16000
           OR (ref->>1)::integer - (ref->>0)::integer > 300 THEN RETURN false; END IF;
    END LOOP;
    RETURN true;
END $$;
ALTER TABLE execution_journal DROP CONSTRAINT p1_trace_contract;
ALTER TABLE execution_journal ADD CONSTRAINT p1_trace_contract CHECK (coalesce((
    (decision_trace IS NULL AND event_type NOT IN ('p1_trace_started','p1_trace_result'))
    OR (decision_trace IS NOT NULL AND stage='p1' AND evaluation_id IS NULL
        AND event_type IN ('p1_trace_started','p1_trace_result')
        AND coalesce(valid_p1_trace(decision_trace),false)
        AND ((event_type='p1_trace_started' AND decision_trace->>'validation'='pending' AND reason_code='question_started')
          OR (event_type='p1_trace_result' AND decision_trace->>'validation'<>'pending'
              AND ((decision_trace->>'validation'='proposed' AND reason_code='proposed')
                OR (decision_trace->>'validation'='missing' AND reason_code='missing')
                OR (decision_trace->>'validation'='evidence_only' AND reason_code='evidence_only')
                OR (decision_trace->>'validation'='rejected' AND reason_code IN
                    ('invalid_schema','invalid_literal','invalid_typed_fact','technical_failure',
                     'new_evidence_needs_review','guard_rejected','privacy_withheld'))))))
),false));

COMMIT;
