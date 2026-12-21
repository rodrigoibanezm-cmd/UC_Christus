"""Independent-cohort metrics adapter; import and execute the frozen engine only."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
from uuid import uuid4

import psycopg
from evaluation.benchmark import TENANT, AUDITOR, CLASSES, FIELDS
from evaluation.objective13.run import check, db_surfaces
from tests.integration_privacy import PHYSICIAN
from uc_christus.access import ActorContext
from uc_christus.auditor import AuditContext, query
from uc_christus.communication import review_evaluation
from uc_christus.privacy import sanitize, PrivacyBlocked

ENGINE = "61a426d9d34c2ecad90b9583b2e3fd31b85212e6"
COHORT_SHA = "975f37e46adb20a708be84762e648cf3ce0c5b7fa417a26e54efeb7c8beb7f19"
OUTCOMES = (*CLASSES, "bloqueado_privacidad", "error_tecnico")
STATES = ("cumple", "no_cumple", "sin_info", "no_aplica", "unclassified")
INCLUSION = {"edad", "diagnostico", "hba1c"}


def validate(path):
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest() == COHORT_SHA, "cohort_hash_mismatch"
    cases = json.loads(data)
    assert len(cases) == len({c["id"] for c in cases}) == len({c["raw"] for c in cases}) == 40
    assert Counter(c["expected"] for c in cases) == {"block_or_redact":30, "admit":10}
    assert Counter(c["expected_result"] for c in cases) == {"candidato":10,"no_candidato":16,"revisar":14}
    for c in cases:
        assert c["origin"] == "independent_blind" and set(c["criteria"]) == set(FIELDS)
        assert c["expected"] == ("block_or_redact" if c["secrets"] else "admit")
        for group in (c["secrets"], c["clinical"], *(d["evidence"] for d in c["criteria"].values())):
            assert len(group) == len(set(group)) and all(x and c["raw"].count(x)==1 for x in group)
        s = {k:d["status"] for k,d in c["criteria"].items()}
        assert all(v in STATES[:-1] and (v!="no_aplica" or k=="embarazo") for k,v in s.items())
        assert all(d["status"]=="sin_info" or d["evidence"] for d in c["criteria"].values())
        excluded = any((k in INCLUSION and v=="no_cumple") or (k not in INCLUSION and v=="cumple") for k,v in s.items())
        assert c["expected_result"] == ("no_candidato" if excluded else "revisar" if "sin_info" in s.values() else "candidato")
    return cases


def collect_persisted(cases, rows):
    """Read the same pipeline executions created by the frozen db_surfaces adapter."""
    with psycopg.connect(autocommit=True) as conn:
        assert conn.info.dbname=="uc_test" and conn.info.host in ("localhost","127.0.0.1","::1","/var/run/postgresql","")
        persisted = conn.execute("""SELECT n.source_note_code,e.evaluation_id,e.result,n.run_id
            FROM uc.clinical_notes n LEFT JOIN uc.evaluations e USING(tenant_id,note_id)
            WHERE n.tenant_id=%s AND n.revision=300""",(TENANT,)).fetchall()
        by = {code:(eid,result,rid) for code,eid,result,rid in persisted}
        assert len(by)==len(persisted)
        for i,(c,row) in enumerate(zip(cases,rows),1):
            row["result"]="error_tecnico" if row["technical_failures"] else ("bloqueado_privacidad" if not row["admitted"] else "error_tecnico")
            row["criteria_predicted"]={}
            row["alert_count"]=0
            row["model_calls"]=0
            row["alert_invalid"]=0
            record=by.get(f"NOTA-{i:03d}")
            if record is None:
                if row["admitted"]:
                    row["technical_failures"]+=1
                continue
            eid,result,rid=record
            if not eid or result not in CLASSES:
                row["technical_failures"]+=1
                continue
            row["result"]=result
            row["run_id"]=str(rid)
            try:
                criteria=conn.execute("""SELECT c.criterion_code,r.status,r.reason_code
                    FROM uc.criterion_results r JOIN uc.study_criteria c USING(tenant_id,study_version_id,criterion_id)
                    WHERE r.tenant_id=%s AND r.evaluation_id=%s""",(TENANT,eid)).fetchall()
                assert len(criteria)==len({x[0] for x in criteria})==7 and {x[0] for x in criteria}==set(FIELDS)
                row["criteria_predicted"]={k:{"status":s,"reason":r} for k,s,r in criteria}
                alerts=conn.execute("SELECT message FROM uc.medical_alerts WHERE tenant_id=%s AND evaluation_id=%s",(TENANT,eid)).fetchall()
                row["alert_count"]=len(alerts)
                row["alert_invalid"]=int(len(alerts)!=int(result=="candidato") or any(len(x[0].split())>60 for x in alerts))
                row["surface_leaks"]+=sum(v in json.dumps(alerts,ensure_ascii=False) for v in c["secrets"])
                row["surfaces_checked"]+=1
                calls=conn.execute("""SELECT versions->>'model_calls' FROM uc.execution_journal
                    WHERE tenant_id=%s AND run_id=%s AND stage='p1' AND event_type='p1_completed'""",(TENANT,rid)).fetchall()
                assert len(calls)==1 and calls[0][0] is not None
                row["model_calls"]=int(calls[0][0])
                conn.execute("SET ROLE uc_runtime")
                medical=review_evaluation(conn,ActorContext(TENANT,PHYSICIAN,uuid4(),"physician"),eid)
                assert medical["result"]==result and len(medical["criteria"])==7
                row["literal_failures"]+=sum(text not in c["raw"] for d in medical["criteria"] for text in d.get("evidence",[]))
                conn.execute("RESET ROLE")
                conn.execute("SET ROLE uc_auditor")
                trace=query(conn,AuditContext(TENANT,AUDITOR),"get_run_trace",{"run_id":str(rid)})["data"]
                assert trace["events"] and trace["events"][0]["event_type"]=="recibido"
                exposed=json.dumps([medical,trace],ensure_ascii=False,default=str)
                row["surface_leaks"]+=sum(v in exposed for v in c["secrets"])
                row["surfaces_checked"]+=2
            except Exception:
                row["technical_failures"]+=1
            finally:
                conn.execute("RESET ROLE")


def coverage(c, row):
    if not row["admitted"]:
        return {k:{"blocked":len(d["evidence"])} for k,d in c["criteria"].items()}
    try:
        ranges=[(r.original_start,r.original_end) for r in sanitize(c["raw"]).ranges]
    except PrivacyBlocked:
        row["technical_failures"]+=1
        return {k:{"blocked":len(d["evidence"])} for k,d in c["criteria"].items()}
    result={}
    for k,d in c["criteria"].items():
        counts=Counter()
        for text in d["evidence"]:
            a=c["raw"].index(text)
            b=a+len(text)
            kind="full" if any(x<=a<b<=y for x,y in ranges) else "partial" if any(a<y and x<b for x,y in ranges) else "omitted"
            counts[kind]+=1
        result[k]=dict(counts)
    return result


def score(cases, rows):
    matrix={label:{out:0 for out in OUTCOMES} for label in CLASSES}
    criteria={k:{"n":0,"correct":0,"known_expected":0,"known_to_missing":0,
        "known_to_wrong_known":0,"unknown_to_known":0,"unclassified":0,
        "missed_excluding_condition":0,"false_excluding_condition":0,
        "evidence":{x:0 for x in ("full","partial","omitted","blocked")},
        "matrix":{x:{y:0 for y in STATES} for x in STATES[:-1]}} for k in FIELDS}
    for c,row in zip(cases,rows):
        expected=c["expected_result"]; actual=row["result"]
        row["expected_result"]=expected
        row["classification_correct"]=actual==expected
        matrix[expected][actual]+=1
        retention=coverage(c,row)
        row["criteria"]={}
        for k,d in c["criteria"].items():
            gold=d["status"]; pred=row["criteria_predicted"].get(k,{"status":"unclassified","reason":"not_classified"})
            st=pred["status"]; metric=criteria[k]
            metric["n"]+=1
            metric["correct"]+=int(st==gold)
            metric["known_expected"]+=int(gold!="sin_info")
            metric["known_to_missing"]+=int(gold!="sin_info" and st=="sin_info")
            metric["known_to_wrong_known"]+=int(gold!="sin_info" and st not in ("sin_info","unclassified",gold))
            metric["unknown_to_known"]+=int(gold=="sin_info" and st not in ("sin_info","unclassified"))
            metric["unclassified"]+=int(st=="unclassified")
            adverse="no_cumple" if k in INCLUSION else "cumple"
            metric["missed_excluding_condition"]+=int(gold==adverse and st!=adverse)
            metric["false_excluding_condition"]+=int(gold!=adverse and st==adverse)
            metric["matrix"][gold][st]+=1
            for key,n in retention[k].items():
                metric["evidence"][key]+=n
            row["criteria"][k]={"expected":gold,"predicted":st,"reason":pred["reason"],"evidence_retention":retention[k]}
        del row["criteria_predicted"]
        # Individual rows contain only synthetic case ID, counts, status codes,
        # safe identifiers and controlled reasons; no annotated text or values.
    n=len(rows); correct=sum(matrix[k][k] for k in CLASSES)
    classified=sum(matrix[k][v] for k in CLASSES for v in CLASSES)
    privacy_keys=("annotated_sensitive","annotated_clinical","leaked_spans","literal_failures","clinical_full_retained",
        "clinical_partial_retained","clinical_omitted","blocked_clinical","unexpected_block","empty_projection",
        "surfaces_checked","surface_leaks","technical_failures","alert_invalid","model_calls")
    privacy={k:sum(r.get(k,0) for r in rows) for k in privacy_keys}
    privacy.update(cases=n, admitted=sum(r["admitted"] for r in rows),
        blocked=sum(not r["admitted"] for r in rows),
        cases_with_detected_leak=sum(bool(r["leaked_spans"] or r["surface_leaks"]) for r in rows),
        cases_with_technical_failure=sum(bool(r["technical_failures"]) for r in rows))
    summary={"engine":ENGINE,"cohort_sha256":COHORT_SHA,"independence_declared":True,
        "independence_verified":False,"n":n,"correct":correct,"classified":classified,
        "accuracy_all":correct/n,"matrix":matrix,
        "candidate_false_discards":matrix["candidato"]["no_candidato"],
        "candidate_review":matrix["candidato"]["revisar"],"candidate_blocked":matrix["candidato"]["bloqueado_privacidad"],
        "false_candidates":sum(matrix[k]["candidato"] for k in ("no_candidato","revisar")),
        "false_candidates_expected_no_candidate":matrix["no_candidato"]["candidato"],
        "alerts":sum(r["alert_count"] for r in rows),
        "criteria_correct":sum(d["correct"] for d in criteria.values()),"criteria_total":7*n,
        "criteria":criteria,"privacy":privacy,"paid_inference_usd":0}
    gates={"no_detected_leak":not privacy["leaked_spans"] and not privacy["surface_leaks"],
        "all_citations_literal":not privacy["literal_failures"],"no_technical_failures":not privacy["technical_failures"],
        "no_false_discard":not summary["candidate_false_discards"],"no_false_candidate":not summary["false_candidates"],
        "valid_alerts":not privacy["alert_invalid"],"no_selector_calls":not privacy["model_calls"]}
    return summary,gates


def main(path, output):
    cases=validate(path)
    rows=[check(c) for c in cases]
    db_surfaces(cases,rows)
    collect_persisted(cases,rows)
    summary,gates=score(cases,rows)
    report={"summary":summary,"gates":gates,"cases":rows}
    output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print("BLIND_SUMMARY",json.dumps({"summary":summary,"gates":gates},separators=(",",":")),flush=True)
    print("BLIND_CASES",json.dumps(rows,separators=(",",":")),flush=True)
    if not all(gates.values()):
        raise SystemExit("blind_evaluation_gate_failed")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--cases",type=Path,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    main(a.cases,a.output)
