"""PostgreSQL integration preflight. Fake provider; no API credentials."""
from pathlib import Path
import tempfile
from uuid import UUID, uuid4

import psycopg
from evaluation.objective28.run import pipeline,TENANT,ACTOR,PHYSICIAN,SCIENTIST
from evaluation.objective28.test_run import fixture,mock_reading,FakeProvider
from uc_christus.fixture_privacy import VERSION
from uc_christus.ingress import Context,NoteInput,admit,_context
from uc_christus.p1_service import P1Error
from uc_christus.local_evidence import LocalEvidenceStore
from uc_christus.p2_service import publish_est01
from uc_christus.access import ActorContext
from uc_christus.auditor import AuditContext, AuditError, query


def main():
    case,source=fixture()
    with tempfile.TemporaryDirectory() as tmp, psycopg.connect(autocommit=True) as conn:
        conn.execute("SET ROLE uc_runtime")
        d=Path(tmp)/"evidence";d.mkdir(mode=0o700)
        store=LocalEvidenceStore(d);fallback=Path(tmp)/"incidents.jsonl"
        study=publish_est01(conn,ActorContext(TENANT,SCIENTIST,uuid4(),"scientific"))
        fake=FakeProvider(mock_reading())
        row=pipeline(conn,case,source["texto"],source,study,store,fallback,fake,code="NOTA-900",patient="PAC-900")
        assert row["actual"]=="candidato" and row["criteria_correct"]==7
        assert all(row[k] for k in ("p3_valid","persisted_valid","literal_valid","alert_valid","alert_created"))
        assert fake.attempts==1
        conn.execute("RESET ROLE");conn.execute("SET ROLE uc_auditor")
        try:
            query(conn,AuditContext(UUID("10000000-0000-0000-0000-000000000002"),
                UUID("20000000-0000-0000-0000-000000000005")),"get_evaluation",{"evaluation_id":row["evaluation_id"]})
        except AuditError:
            pass
        else:
            raise AssertionError("cross_tenant_read_allowed")
        finally:
            conn.execute("RESET ROLE");conn.execute("SET ROLE uc_runtime")
        # Modifying any raw fixture, even only its suffix, must block before provider.
        ctx=Context(TENANT,ACTOR,uuid4())
        rejected=admit(conn,ctx,NoteInput("NOTA-901","PAC-901",PHYSICIAN,"7","1",source["texto"]+" "),
                       fallback,evidence_store=store,privacy_version=VERSION)
        assert rejected.status=="bloqueado_privacidad"
        assert fake.attempts==1
        # Malformed output results in durable error_tecnico; no P2 or alert.
        broken=FakeProvider({})
        try:
            pipeline(conn,case,source["texto"],source,study,store,fallback,broken,code="NOTA-902",patient="PAC-902")
        except P1Error:
            pass
        else:
            raise AssertionError("malformed_model_output_not_rejected")
        with conn.transaction():
            _context(conn,ctx)
            status=conn.execute("""SELECT e.pipeline_status,e.result FROM uc.evaluations e
                JOIN uc.clinical_notes n USING(tenant_id,note_id)
                WHERE n.tenant_id=%s AND n.source_note_code='NOTA-902'""",(TENANT,)).fetchone()
            assert status==("error_tecnico",None)
            checks=conn.execute("""SELECT count(*) FROM uc.execution_journal j JOIN uc.evaluations e USING(tenant_id,run_id)
                JOIN uc.clinical_notes n USING(tenant_id,note_id)
                WHERE n.tenant_id=%s AND n.source_note_code='NOTA-902' AND j.event_type='p1_failed'""",(TENANT,)).fetchone()[0]
            assert checks==1
        print("operational_preflight_ok: candidate/alert/P3, altered_raw_blocked, malformed_output_rejected")


if __name__=="__main__":
    try:
        main()
    except Exception as e:
        import traceback
        print("operational_preflight_failed",type(e).__name__,[(Path(f.filename).name,f.lineno) for f in traceback.extract_tb(e.__traceback__)][-6:])
        raise SystemExit(1) from None
