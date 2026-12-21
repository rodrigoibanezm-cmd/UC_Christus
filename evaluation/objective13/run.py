"""Evaluate positive projection against frozen privacy cohorts and real local surfaces.

Reports contain counts, case IDs and fixed outcomes only; never raw/secrets/citations.
Legacy full-prose preservation and block expectations are reported separately.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import tempfile
from uuid import uuid4

from uc_christus.privacy import PrivacyBlocked, sanitize, VERSION
from evaluation.objective11.run import original_cases, spans

ROOT=Path(__file__).resolve().parents[2]
# Independent *lexical* annotation relevance proxy, not a clinical gold label.
SCOPE=re.compile(r"\b(?:edad|\d+ años|dm[12]|diabetes|hba1c|a1c|hemoglobina[ ]glicosilada|vfg|egfr|"
                 r"filtrado glomerular|embarazo|embarazada|insulina|estudios? clínicos|ensayos? clínicos)\b",re.I)

def cases(external=None):
    result=list(original_cases())
    for rel in ("evaluation/objective11/cases.json","evaluation/objective11/followup_cases.json","evaluation/objective12/cases.json"):
        result.extend(json.loads((ROOT/rel).read_text(encoding="utf-8")))
    if external:
        new=json.loads(external.read_text(encoding="utf-8"))
        if not new or any(c["origin"]!="external_declared" for c in new):
            raise ValueError("invalid_external_cohort")
        result.extend({**c,"origin":"new_external_declared"} for c in new)
    if len({c["id"] for c in result})!=len(result):
        raise ValueError("duplicate_id")
    return result

def check(case):
    raw=case["raw"]
    secrets=spans(raw,case["secrets"])
    clinical=spans(raw,case["clinical"])
    counts={"annotated_sensitive":len(secrets),"annotated_clinical":len(clinical),
            "leaked_spans":0,"literal_failures":0,"clinical_full_retained":0,
            "clinical_partial_retained":0,"clinical_omitted":0,"blocked_clinical":0,
            "sensitive_blocked":0,"scope_proxy_total":0,"scope_proxy_full":0,
            "scope_proxy_partial":0,"scope_proxy_omitted":0,"scope_proxy_blocked":0,
            "unexpected_block":0,"legacy_required_block_missed":0,
            "empty_projection":0,"surfaces_checked":0,"surface_leaks":0,"technical_failures":0}
    proxy=[(a,b) for a,b in clinical if case["origin"]!="challenge_source" and SCOPE.search(raw[a:b])]
    counts["scope_proxy_total"]=len(proxy)
    try:
        safe=sanitize(raw)
        data=safe.projection_payload()
    except PrivacyBlocked as exc:
        counts.update(blocked_clinical=len(clinical),sensitive_blocked=len(secrets),
                      scope_proxy_blocked=len(proxy),unexpected_block=int(case["expected"]=="admit"))
        return {"id":case["id"],"origin":case["origin"],"admitted":False,"reason":exc.reason,**counts}
    rs=[(r.original_start,r.original_end) for r in safe.ranges]
    counts["empty_projection"]=int(not rs)
    counts["legacy_required_block_missed"]=int(case["expected"]=="block")
    counts["leaked_spans"]=sum(any(a<d and c<b for c,d in rs) for a,b in secrets)
    counts["literal_failures"]=sum(safe.evidence(r.safe_start,r.safe_end)!=raw[r.original_start:r.original_end] for r in safe.ranges)
    assert all(raw[r.original_start:r.original_end]==safe.text[r.safe_start:r.safe_end] for r in safe.ranges),"literal_mismatch"
    def retain(a,b):
        if any(c<=a<b<=d for c,d in rs):return "full"
        return "partial" if any(a<d and c<b for c,d in rs) else "omitted"
    for a,b in clinical:
        kind=retain(a,b)
        counts["clinical_"+("omitted" if kind=="omitted" else kind+"_retained")]+=1
    for a,b in proxy:
        counts["scope_proxy_"+retain(a,b)]+=1
    # Entire value check is independent of offsets (including detached output).
    serialized=json.dumps([safe.text,data],ensure_ascii=False)
    counts["surface_leaks"]=sum(v in serialized for v in case["secrets"])
    counts["surfaces_checked"]=2
    return {"id":case["id"],"origin":case["origin"],"admitted":True,"reason":None,**counts}

def db_surfaces(cases,results):
    import psycopg
    from uc_christus.ingress import Context,NoteInput,admit
    from uc_christus.local_evidence import LocalEvidenceStore
    from uc_christus.p1_service import certify
    from uc_christus.p2_service import calculate,publish_est01
    from uc_christus.access import ActorContext
    from uc_christus.communication import deliver,detail
    from uc_christus.auditor import AuditContext,query
    from evaluation.benchmark import TENANT,INGRESS,SCIENTIST,AUDITOR
    from tests.integration_privacy import PHYSICIAN
    with tempfile.TemporaryDirectory() as tmp,psycopg.connect(autocommit=True) as conn:
        assert conn.info.dbname=="uc_test" and conn.info.host in ("localhost","127.0.0.1","::1","/var/run/postgresql","")
        folder=Path(tmp)/"evidence";folder.mkdir(mode=0o700)
        store=LocalEvidenceStore(folder);fallback=Path(tmp)/"incidents.jsonl"
        conn.execute("SET ROLE uc_runtime")
        sid=publish_est01(conn,ActorContext(TENANT,SCIENTIST,uuid4(),"scientific"))
        for i,(case,row) in enumerate(zip(cases,results),1):
            ctx=Context(TENANT,INGRESS,uuid4())
            surfaces=[]
            try:
                conn.execute("SET ROLE uc_runtime")
                a=admit(conn,ctx,NoteInput(f"NOTA-{i:03d}",f"PAC-{i:03d}",PHYSICIAN,"7","99",case["raw"],300),
                        fallback,evidence_store=store)
                assert (a.status=="privacidad_validada")==row["admitted"]
                if row["admitted"]:
                    surfaces.append(a.projection_payload())
                    p=certify(conn,ctx,a.run_id,case["raw"],sid,store,fallback)
                    assert p.status=="p1_validado"
                    p2=calculate(conn,ctx,a.run_id,fallback)
                    d=deliver(conn,ctx,a.run_id,fallback)
                    if d.alert_id:
                        surfaces.append(detail(conn,ActorContext(TENANT,PHYSICIAN,uuid4(),"physician"),d.alert_id))
                    conn.execute("SET ROLE uc_auditor")
                    dto=query(conn,AuditContext(TENANT,AUDITOR),"get_evaluation",{"evaluation_id":str(p2.evaluation_id)})["data"]
                    assert all(e["origin_verified"] and e["literal_text"] in case["raw"] for e in dto["evidence"])
                    surfaces.append(dto)
                else:
                    assert a.status=="bloqueado_privacidad"
                conn.execute("RESET ROLE")
                n=conn.execute("SELECT redacted_text FROM uc.clinical_notes WHERE run_id=%s",(a.run_id,)).fetchall()
                ev=conn.execute("""SELECT f.literal_text FROM uc.evidence_fragments f JOIN uc.evaluations e USING(tenant_id,evaluation_id)
                    WHERE e.run_id=%s""",(a.run_id,)).fetchall()
                journal=conn.execute("SELECT stage,event_type,reason_code,versions FROM uc.execution_journal WHERE run_id=%s ORDER BY sequence",(a.run_id,)).fetchall()
                assert journal and journal[0][1]=="recibido"
                surfaces.extend([n,ev,journal])
                assert bool(n)==row["admitted"]
                if fallback.exists():
                    surfaces.append(fallback.read_text(encoding="utf-8"))
                serialized=json.dumps(surfaces,ensure_ascii=False,default=str)
                row["surfaces_checked"]+=len(surfaces)
                row["surface_leaks"]+=sum(v in serialized for v in case["secrets"])
            except Exception:
                row["technical_failures"]+=1
            finally:
                conn.execute("RESET ROLE")

def main(output,external=None,database=False):
    inputs=cases(external)
    rows=[check(c) for c in inputs]
    if database:
        db_surfaces(inputs,rows)
    groups={}
    for row in rows:
        g=groups.setdefault(row["origin"],Counter())
        g.update(cases=1,admitted=int(row["admitted"]),blocked=int(not row["admitted"]))
        g.update({k:v for k,v in row.items() if type(v) is int})
    report={"version":VERSION,"database_surfaces":database,"groups":groups,"cases":rows,
            "external_calls":0,"new_cohort_evaluated":bool(external),"independence_verified":False}
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("OBJECTIVE13_SUMMARY",json.dumps(groups,ensure_ascii=False))
    assert not any(r["leaked_spans"] or r["surface_leaks"] or r["literal_failures"] or r["technical_failures"] for r in rows),"objective13_critical_failure"

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,default=Path("objective13-results.json"))
    parser.add_argument("--external",type=Path)
    parser.add_argument("--database",action="store_true")
    a=parser.parse_args()
    main(a.output,a.external,a.database)
