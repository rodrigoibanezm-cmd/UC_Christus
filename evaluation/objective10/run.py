"""Reevaluate frozen objective 9 cohorts and new objective 10 holdout.
Run only in disposable local uc_test. No external selector.
"""
import argparse
import json
from pathlib import Path
import tempfile
from uuid import uuid4
import psycopg
from evaluation.generalization.run import predict, score
from evaluation.benchmark import TENANT, SCIENTIST
from uc_christus.access import ActorContext
from uc_christus.local_evidence import LocalEvidenceStore
from uc_christus.p2_service import publish_est01
from uc_christus.privacy import sanitize, PrivacyBlocked

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/"generalization"
COHORTS={
    "primary":(OLD/"notes.json",OLD/"expected.json"),
    "diagnostic":(OLD/"diagnostic_notes.json",OLD/"diagnostic_expected.json"),
    "holdout":(HERE/"notes.json",HERE/"expected.json"),
}
def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def main(output):
    inputs={k:read(v[0]) for k,v in COHORTS.items()}
    all_notes=[n for rows in inputs.values() for n in rows]
    assert len(all_notes)==54 and len({n["nota_id"] for n in all_notes})==54
    predictions={}
    privacy=[]
    with tempfile.TemporaryDirectory() as tmp, psycopg.connect(autocommit=True) as conn:
        if conn.info.dbname!="uc_test" or conn.info.host not in ("localhost","127.0.0.1","::1","/var/run/postgresql",""):
            raise RuntimeError("disposable_local_uc_test_required")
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
            predictions[k]=[]
            for n in rows:
                p=predict(conn,n,physicians[n["medico_id"]],sid,store,fallback)
                _,marker,suffix=n["texto"].partition("Datos de contacto:")
                if marker:
                    name=suffix.strip().partition(",")[0]
                    persisted=conn.execute("""SELECT redacted_text FROM uc.clinical_notes WHERE run_id=%s""",(p["run_id"],)).fetchall()
                    assert all(name not in row[0] for row in persisted),"contact_name_leak"
                    p["contact_name_check"]=True
                predictions[k].append(p)
        metadata=conn.execute("""SELECT count(*) FROM uc.clinical_facts f JOIN uc.evaluations e USING(tenant_id,evaluation_id)
            JOIN uc.clinical_notes n USING(tenant_id,note_id) WHERE n.revision=200 AND f.source='metadata'
            AND f.field_code='sex' AND f.normalized_value=to_jsonb(n.biological_sex_code)""").fetchone()[0]
    # Privacy cases have separate security expectations, not clinical labels.
    for i,case in enumerate(read(HERE/"privacy_cases.json"),1):
        try:
            safe=sanitize(case["raw"])
            status="admitted"
            passed=all(v not in safe.text for v in case["secrets"])
        except PrivacyBlocked:
            status="blocked"
            passed=True
        privacy.append({"case":i,"status":status,"passed":passed,"historical_required_block":case.get("must_block",False),
                        "historical_block_missed":bool(case.get("must_block",False) and status=="admitted")})
    # Labels only after every prediction.
    report={"cohorts":{k:score(read(v[1]),predictions[k]) for k,v in COHORTS.items()},
            "privacy_cases":privacy,"metadata_facts":metadata,"real_llm_calls":0}
    output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print("OBJECTIVE10_JSON",json.dumps(report,ensure_ascii=False,separators=(",",":")))
    assert all(p["passed"] for p in privacy),"privacy_control_failure"

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,default=Path("objective10-results.json"))
    main(parser.parse_args().output)
