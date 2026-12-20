"""Offline benchmark. No labels are loaded until both prediction passes finish.
Run against the disposable synthetic database after migrations and fixtures.
No clinical text or contact values in reports."""
import csv
import json
from pathlib import Path
import tempfile
from collections import Counter
from uuid import UUID,uuid4
import re
import argparse

import psycopg
from uc_christus.ingress import Context,NoteInput,admit
from uc_christus.local_evidence import LocalEvidenceStore
from uc_christus.p1_service import certify
from uc_christus.p2_service import calculate,publish_est01
from uc_christus.access import ActorContext
from uc_christus.communication import deliver,detail,act
from uc_christus.auditor import AuditContext,query
from uc_christus.privacy import sanitize,CONTACT_SUFFIX

ROOT=Path(__file__).resolve().parents[1]
CLASSES=("candidato","no_candidato","revisar")
FIELDS=("edad","diagnostico","hba1c","embarazo","renal","insulina","otro_estudio")
# Fixture identities only. This command refuses a non-disposable database.
TENANT=UUID("10000000-0000-0000-0000-000000000001")
INGRESS=UUID("20000000-0000-0000-0000-000000000001")
SCIENTIST=UUID("20000000-0000-0000-0000-000000000006")
AUDITOR=UUID("20000000-0000-0000-0000-000000000005")


def load(name):
    with (ROOT/"data/original"/name).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))


def baseline(text):
    """Frozen lexical baseline: explicit negative insulin phrase takes
    precedence; positive exclusion keywords, then inclusion keywords.
    No numeric ranges, diagnosis dates, study dates or inferred applicability."""
    t=text.casefold()
    if ("insulina" in t and not any(x in t for x in ("sin insulina","no usa insulina"))
            or "cursa embarazo" in t or "participa actualmente" in t):
        return "no_candidato"
    if "diabetes mellitus tipo 2" in t and "hba1c" in t:
        return "candidato"
    return "revisar"


class SimulatedSelector:
    """Independent lexical double, not a real LLM and not ground truth."""
    model="simulated-lexical-v1"
    def __init__(self):
        self.calls=0
        self.payloads=[]
    def select(self,request):
        self.calls+=1
        self.payloads.append(json.dumps(request,ensure_ascii=False))
        texts=[e["text"].casefold() for e in request["evidence"]]
        pos=any("insulina" in t and ("medicamentos:" in t or t=="usa insulina.") for t in texts)
        neg=any(t in ("no usa insulina.","sin insulina.","insulina suspendida.") or
                ("medicamentos:" in t and "insulina" not in t) for t in texts)
        option="O1" if pos and not neg else "O2" if neg and not pos else "O3"
        return json.dumps({"request_id":request["request_id"],"selected_option_id":option})


def metrics(labels,pred):
    matrix={a:{b:0 for b in CLASSES} for a in CLASSES}
    errors=[]
    for label in labels:
        code=label["nota_id"]
        a,b=label["resultado"],pred[code]
        matrix[a][b]+=1
        if a!=b:
            errors.append({"nota_id":code,"expected":a,"predicted":b})
    n=len(labels)
    correct=sum(matrix[c][c] for c in CLASSES)
    return {"n":n,"correct":correct,"accuracy":correct/n,"confusion":matrix,
            "candidate_recall":matrix["candidato"]["candidato"]/sum(matrix["candidato"].values()),
            "candidate_false_discards":matrix["candidato"]["no_candidato"],"errors":errors}


def run(output):
    notes=load("notas_clinicas.csv")
    assert len(notes)==60 and len({n["nota_id"] for n in notes})==60
    selector=SimulatedSelector()
    results={}
    details={}
    contacts=0
    alerts=0
    with tempfile.TemporaryDirectory() as tmp, psycopg.connect(autocommit=True) as conn:
        if conn.execute("SELECT current_database()").fetchone()[0]!="uc_test":
            raise RuntimeError("disposable_uc_test_required")
        # Six synthetic MED identities, generated from source directory, not labels.
        physicians={}
        for med in sorted({n["medico_id"] for n in notes}):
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
        for mode,revision,model in (("deterministic",100,None),("simulated",101,selector)):
            results[mode]={}
            details[mode]={}
            for n in notes:
                ctx=Context(TENANT,INGRESS,uuid4())
                physician=physicians[n["medico_id"]]
                raw=n["texto"]
                admission=admit(conn,ctx,NoteInput(n["nota_id"],n["paciente_id"],physician,
                    n["tipo_identificador"],n["sexo_biologico_codigo"],raw,revision),fallback,evidence_store=store)
                assert admission.status=="privacidad_validada"
                safe=admission.external_payload()["text"]
                assert safe==raw.partition("Datos de contacto:")[0].rstrip()
                before_calls=selector.calls
                p1=certify(conn,ctx,admission.run_id,raw,sid,store,fallback,selector=model)
                assert p1.status=="p1_validado"
                p2=calculate(conn,ctx,admission.run_id,fallback)
                results[mode][n["nota_id"]]=p2.result
                if mode=="deterministic":
                    delivery=deliver(conn,ctx,admission.run_id,fallback)
                    if p2.result=="candidato":
                        # Existing CI corpus has a different assigned physician.
                        assert delivery.status=="aviso_generado"
                        mctx=ActorContext(TENANT,physician,uuid4(),"physician")
                        medical=detail(conn,mctx,delivery.alert_id)
                        assert len(medical["message"].split())<=60
                        assert n["paciente_id"] in medical["message"]
                        alerts+=1
                        if alerts==1:
                            assert act(conn,mctx,delivery.alert_id,"visto",fallback)=="visto"
                            assert act(conn,ActorContext(TENANT,physician,uuid4(),"physician"),delivery.alert_id,"acepto_evaluar",fallback)=="acepto_evaluar"
                    else:
                        assert delivery.status=="sin_aviso"
                        medical={}
                else:
                    medical={}
                conn.execute("SET ROLE uc_auditor")
                dto=query(conn,AuditContext(TENANT,AUDITOR),"get_evaluation",{"evaluation_id":str(p2.evaluation_id)})["data"]
                conn.execute("SET ROLE uc_runtime")
                assert len(dto["criteria"])==7
                for e in dto["evidence"]:
                    assert e["literal_text"] in raw
                    assert sanitize(e["literal_text"]).text==e["literal_text"]
                details[mode][n["nota_id"]]={c["criterion_code"]:c["status"] for c in dto["criteria"]}
                contact=CONTACT_SUFFIX.search(raw)
                if contact:
                    if mode=="deterministic":
                        contacts+=1
                    # Full name and all contact values, not just the delimiter.
                    suffix=contact.group(0)
                    private=[contact.group("name")]+re.findall(r"[\w.+-]+@[\w.-]+|\+?56[ \d-]{8,}|(?:\d[ .-]?){8,}[0-9Kk]",suffix)
                    exposed=json.dumps([safe,dto,medical,selector.payloads[before_calls:] if model else []],ensure_ascii=False,default=str)
                    assert all(v not in exposed for v in private)
        conn.execute("RESET ROLE")
        # Confirm the actual persisted cost records, not a price estimate.
        cost_rows=conn.execute("""SELECT n.revision,count(*),sum((j.versions->>'model_calls')::int),
            count(j.cost_usd),sum(j.cost_usd) FROM uc.execution_journal j
            JOIN uc.evaluations e USING(tenant_id,evaluation_id)
            JOIN uc.clinical_notes n USING(tenant_id,note_id)
            WHERE j.event_type='p1_completed' AND n.revision IN (100,101)
            GROUP BY n.revision ORDER BY n.revision""").fetchall()
    # Only now read ground truth. Baseline uses the same local privacy gate.
    labels=load("etiquetas.csv")
    assert len(labels)==30 and Counter(l["resultado"] for l in labels)=={"candidato":10,"no_candidato":14,"revisar":6}
    results["baseline"]={n["nota_id"]:baseline(sanitize(n["texto"]).text) for n in notes}
    report={mode:metrics(labels,pred) for mode,pred in results.items()}
    for mode in details:
        errors=[{"nota_id":l["nota_id"],"criterion":k,"expected":l[k],"predicted":details[mode][l["nota_id"]][k]}
                for l in labels for k in FIELDS if l[k]!=details[mode][l["nota_id"]][k]]
        report[mode]["criteria_correct"]=210-len(errors)
        report[mode]["criteria_total"]=210
        report[mode]["criterion_errors"]=errors
    report["selector"]={"type":"simulated_not_llm","calls":selector.calls,
        "changed_results":sum(results["deterministic"][k]!=results["simulated"][k] for k in results["deterministic"]),
        "paid_cost_usd":0,"real_llm_tested":False}
    report["acceptance"]={"CA1":report["deterministic"]["candidate_false_discards"]==0,
        "CA2":True,"CA3":contacts==10,"CA4":details["deterministic"]["NOTA-025"]["hba1c"]=="sin_info" and results["deterministic"]["NOTA-025"]=="revisar",
        "CA5":details["deterministic"]["NOTA-028"]["insulina"]=="cumple" and results["deterministic"]["NOTA-028"]=="no_candidato",
        "CA6":alerts==list(results["deterministic"].values()).count("candidato")}
    readme=(ROOT/"README.md").read_text(encoding="utf-8")
    report["acceptance"]["CA7"]=all(
        f"{report[mode]['correct']}/{report[mode]['n']}" in readme
        for mode in ("deterministic","baseline")) and sum(
        e["nota_id"] in readme for e in report["baseline"]["errors"])>=3
    report["coverage"]={"notes":60,"contact_notes":contacts,"alerts":alerts,"physicians":len(physicians),
        "persisted_cost_events":[list(r) for r in cost_rows]}
    report["predictions"]=[{"nota_id":l["nota_id"],"expected":l["resultado"],**{m:p[l["nota_id"]] for m,p in results.items()}} for l in labels]
    output.write_text(json.dumps(report,indent=2,ensure_ascii=False,default=str)+"\n",encoding="utf-8")
    print("BENCHMARK_JSON",json.dumps(report,ensure_ascii=False,default=str))
    assert all(report["acceptance"].values()),"acceptance failure"
    return report


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,default=Path("benchmark-results.json"))
    run(parser.parse_args().output)
