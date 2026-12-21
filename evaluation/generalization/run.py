"""Separate frozen-corpus evaluation. No changes to clinical runtime."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import tempfile
from uuid import uuid4

import psycopg

from evaluation.benchmark import TENANT, INGRESS, SCIENTIST, AUDITOR, CLASSES
from uc_christus.ingress import Context, NoteInput, admit
from uc_christus.local_evidence import LocalEvidenceStore
from uc_christus.p1_service import certify
from uc_christus.p2_service import calculate, publish_est01
from uc_christus.access import ActorContext
from uc_christus.communication import deliver, detail
from uc_christus.auditor import AuditContext, query

HERE=Path(__file__).resolve().parent
ENGINE="1bc7531fd9033b95d426b5c9c0ee850fc3f99ac2"
PRIMARY="f19167802ec3d9d09c104c5c57907910d683b22a"
DIAGNOSTIC="acaeb02a09e64213023f29507e991a0c277e3739"
OUTCOMES=(*CLASSES,"bloqueado_privacidad","error_tecnico")


def read(name):
    return json.loads((HERE/name).read_text(encoding="utf-8"))


def fingerprint(name):
    return hashlib.sha256((HERE/name).read_bytes()).hexdigest()


def predict(conn,n,physician,sid,store,fallback):
    ctx=Context(TENANT,INGRESS,uuid4())
    raw=n["texto"]
    out={"nota_id":n["nota_id"],"result":"error_tecnico","alert":False}
    exposed=[]
    stage="ingress"
    conn.execute("SET ROLE uc_runtime")
    try:
        a=admit(conn,ctx,NoteInput(n["nota_id"],n["paciente_id"],physician,
            n["tipo_identificador"],n["sexo_biologico_codigo"],raw,200),fallback,evidence_store=store)
        out["admission"]=a.status
        if a.status=="bloqueado_privacidad":
            out["result"]=a.status
        elif a.status=="privacidad_validada":
            exposed.append(a.projection_payload())
            stage="p1"
            p1=certify(conn,ctx,a.run_id,raw,sid,store,fallback,selector=None)
            out["p1"]=p1.status
            if p1.status=="p1_validado":
                stage="p2"
                p2=calculate(conn,ctx,a.run_id,fallback)
                out["result"]=p2.result
                stage="communication"
                d=deliver(conn,ctx,a.run_id,fallback)
                out["delivery"]=d.status
                if d.alert_id:
                    out["alert"]=True
                    m=detail(conn,ActorContext(TENANT,physician,uuid4(),"physician"),d.alert_id)
                    exposed.append(m)
                    out["alert_words"]=len(m["message"].split())
                stage="audit"
                conn.execute("SET ROLE uc_auditor")
                dto=query(conn,AuditContext(TENANT,AUDITOR),"get_evaluation",{"evaluation_id":str(p2.evaluation_id)})["data"]
                exposed.append(dto)
                out["criteria"]={c["criterion_code"]:{"status":c["status"],"reason":c["reason_code"]} for c in dto["criteria"]}
                out["fact_states"]={f["field_code"]:f["state"] for f in dto["facts"]}
                out["evidence_literal"]=all(e["origin_verified"] and e["literal_text"] in raw for e in dto["evidence"])
    except Exception as exc:
        # Never log exception messages or clinical text. Preserve committed P2
        # result if communication/audit fails after classification.
        out["technical_failure"]={"stage":stage,"type":type(exc).__name__}
    finally:
        conn.execute("RESET ROLE")

    run=conn.execute("SELECT run_id FROM uc.execution_runs WHERE tenant_id=%s AND idempotency_key=%s",(TENANT,ctx.request_id)).fetchone()
    if run is None:
        raise RuntimeError("missing_p3_ingress")
    rid=run[0]
    out["run_id"]=str(rid)
    events=conn.execute("""SELECT stage,event_type,reason_code FROM uc.execution_journal
        WHERE tenant_id=%s AND run_id=%s ORDER BY sequence""",(TENANT,rid)).fetchall()
    out["journal"]=[list(e) for e in events]
    assert events and events[0][:2]==("ingress","recibido")
    notes=conn.execute("SELECT redacted_text FROM uc.clinical_notes WHERE tenant_id=%s AND run_id=%s",(TENANT,rid)).fetchall()
    evaluations=conn.execute("SELECT evaluation_id,result FROM uc.evaluations WHERE tenant_id=%s AND run_id=%s",(TENANT,rid)).fetchall()
    alerts=conn.execute("""SELECT a.message FROM uc.medical_alerts a JOIN uc.evaluations e USING(tenant_id,evaluation_id)
        WHERE e.tenant_id=%s AND e.run_id=%s""",(TENANT,rid)).fetchall()
    evidence=conn.execute("""SELECT f.literal_text FROM uc.evidence_fragments f JOIN uc.evaluations e USING(tenant_id,evaluation_id)
        WHERE e.tenant_id=%s AND e.run_id=%s""",(TENANT,rid)).fetchall()
    out["persisted"]={"notes":len(notes),"evaluations":len(evaluations),"alerts":len(alerts),"evidence":len(evidence)}
    if out["result"]=="bloqueado_privacidad":
        assert not notes and not evaluations and not alerts and not evidence
        assert any(e[1]=="bloqueado_privacidad" for e in events)
    if out["result"] in CLASSES:
        assert len(evaluations)==1 and evaluations[0][1]==out["result"]
    if alerts:
        assert out["result"]=="candidato" and all(len(a[0].split())<=60 for a in alerts)
    private=re.findall(r"[\w.+-]+@[\w.-]+\.test",raw)
    if "Persona Ficticia" in raw:
        private.append("Persona Ficticia")
    if private:
        serialized=json.dumps([exposed,notes,alerts,evidence,events],ensure_ascii=False,default=str)
        out["contact_check"]=all(v not in serialized for v in private)
        assert out["contact_check"],"synthetic_contact_leak"
    return out


def score(labels,predictions):
    by_id={p["nota_id"]:p for p in predictions}
    assert len(by_id)==len(labels) and set(by_id)=={l["nota_id"] for l in labels}
    matrix={a:{b:0 for b in OUTCOMES} for a in CLASSES}
    cases=[]
    for label in labels:
        p=by_id[label["nota_id"]]
        matrix[label["resultado"]][p["result"]]+=1
        cases.append({**p,"expected":label["resultado"],"category":label["categoria"],
                      "expected_reason":label["justificacion"],"correct":p["result"]==label["resultado"]})
    n=len(cases)
    counts=Counter(p["result"] for p in cases)
    classified=sum(counts[c] for c in CLASSES)
    correct=sum(p["correct"] for p in cases)
    return {"n":n,"correct":correct,"accuracy_all":correct/n,"classified":classified,
        "coverage":classified/n,"accuracy_classified":correct/classified if classified else None,
        "outcomes":{c:counts[c] for c in OUTCOMES},"matrix":matrix,
        "candidate_false_discards":matrix["candidato"]["no_candidato"],
        "candidate_total":sum(matrix["candidato"].values()),
        "candidate_blocked":matrix["candidato"]["bloqueado_privacidad"],
        "candidate_review":matrix["candidato"]["revisar"],
        "candidate_correct":matrix["candidato"]["candidato"],
        "alerts":sum(p["persisted"]["alerts"] for p in cases),
        "technical_failures":sum("technical_failure" in p for p in cases),
        "contact_checks":sum(p.get("contact_check",False) for p in cases),
        "cases":cases}


def main(output):
    cohorts={"primary":("notes.json","expected.json",30),
             "diagnostic":("diagnostic_notes.json","diagnostic_expected.json",12)}
    # Only note inputs are loaded until ALL predictions have finished.
    inputs={k:read(v[0]) for k,v in cohorts.items()}
    assert all(len(inputs[k])==v[2] for k,v in cohorts.items())
    all_notes=[n for rows in inputs.values() for n in rows]
    assert len({n["nota_id"] for n in all_notes})==42
    predictions={}
    with tempfile.TemporaryDirectory() as tmp, psycopg.connect(autocommit=True) as conn:
        if conn.execute("SELECT current_database()").fetchone()[0]!="uc_test":
            raise RuntimeError("disposable_uc_test_required")
        physicians={}
        for med in sorted({n["medico_id"] for n in all_notes}):
            actor=uuid4()
            conn.execute("INSERT INTO uc.actors(actor_id,subject_ref) VALUES (%s,%s)",(actor,uuid4()))
            conn.execute("INSERT INTO uc.tenant_memberships(tenant_id,actor_id,role_code) VALUES (%s,%s,'physician')",(TENANT,actor))
            physicians[med]=actor
        directory=Path(tmp)/"evidence"
        directory.mkdir(mode=0o700)
        store=LocalEvidenceStore(directory)
        fallback=Path(tmp)/"incidents.jsonl"
        conn.execute("SET ROLE uc_runtime")
        sid=publish_est01(conn,ActorContext(TENANT,SCIENTIST,uuid4(),"scientific"))
        conn.execute("RESET ROLE")
        for k,rows in inputs.items():
            predictions[k]=[predict(conn,n,physicians[n["medico_id"]],sid,store,fallback) for n in rows]
    report={"engine_commit":ENGINE,"primary_freeze":PRIMARY,"diagnostic_freeze":DIAGNOSTIC,
        "mode":"deterministic","real_llm_calls":0,"paid_inference_usd":0,
        "cohorts":{k:score(read(v[1]),predictions[k]) for k,v in cohorts.items()},
        "input_sha256":{name:fingerprint(name) for v in cohorts.values() for name in v[:2]}}
    output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print("GENERALIZATION_JSON",json.dumps(report,ensure_ascii=False,separators=(",",":")))
    # Accuracy is an observation, never a CI threshold. Integrity checks above
    # fail CI if P3, privacy or committed result consistency is broken.


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,default=Path("generalization-results.json"))
    main(parser.parse_args().output)
