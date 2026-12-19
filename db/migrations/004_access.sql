BEGIN;
SET LOCAL search_path = uc, pg_catalog;
-- Fixed table list, no dynamic user input. Each policy checks active identity
-- and tenant membership; auditor has SELECT only on explicitly granted tables.
DO $$
DECLARE tbl text;
BEGIN
    FOREACH tbl IN ARRAY ARRAY['execution_runs','clinical_notes','studies','study_criteria',
        'evaluations','clinical_facts','evidence_fragments','fact_evidence','criterion_results',
        'criterion_facts','medical_alerts','alert_events','execution_journal']
    LOOP
        EXECUTE format('ALTER TABLE uc.%I ENABLE ROW LEVEL SECURITY',tbl);
        EXECUTE format('ALTER TABLE uc.%I FORCE ROW LEVEL SECURITY',tbl);
        EXECUTE format('CREATE POLICY runtime_tenant ON uc.%I FOR ALL TO uc_runtime
            USING (uc.allowed_tenant(tenant_id,false)) WITH CHECK (uc.allowed_tenant(tenant_id,false))',tbl);
        EXECUTE format('CREATE POLICY auditor_tenant ON uc.%I FOR SELECT TO uc_auditor
            USING (uc.allowed_tenant(tenant_id,true))',tbl);
    END LOOP;
END $$;
GRANT SELECT, INSERT ON execution_runs, clinical_notes, studies, study_criteria,
    evaluations, clinical_facts, evidence_fragments, fact_evidence, criterion_results,
    criterion_facts, medical_alerts, alert_events, execution_journal TO uc_runtime;
GRANT UPDATE (status,published_at) ON studies TO uc_runtime;
GRANT UPDATE (kind,rule_type,parameters,ordinal) ON study_criteria TO uc_runtime;
GRANT UPDATE (pipeline_status,result,completed_at) ON evaluations TO uc_runtime;
-- No redacted note body or identity directory for auditor; only evidence fragments
-- approved by the upstream privacy gate, certified outputs and journal.
GRANT SELECT ON execution_runs, studies, study_criteria, evaluations, clinical_facts,
    evidence_fragments, fact_evidence, criterion_results, criterion_facts,
    medical_alerts, alert_events, execution_journal TO uc_auditor;
ALTER TABLE security_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE security_events FORCE ROW LEVEL SECURITY;
CREATE POLICY security_insert ON security_events FOR INSERT TO uc_security WITH CHECK (true);
CREATE POLICY security_read ON security_events FOR SELECT TO uc_security USING (true);
GRANT INSERT, SELECT ON security_events TO uc_security;
-- No public execution of trigger helpers; trigger execution is internal.
REVOKE EXECUTE ON FUNCTION guard_study(), guard_criterion(), guard_evaluation(),
    guard_evidence(), guard_evaluation_update(), guard_alert_event(), assign_journal_sequence(),
    require_ingress_event(), guard_run(), reject_history_change() FROM PUBLIC;
COMMIT;
