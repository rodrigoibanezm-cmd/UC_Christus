"""Replay historical integrated O34 and recorded O36 without calls or DB."""
import argparse,hashlib,json
from pathlib import Path
from evaluation.objective25.run import save,ControlledFailure
from evaluation.objective29.cohort import inputs,labels,allowed_status
from evaluation.objective34.replay import replay as verify_primary
from evaluation.objective36.replay import replay as verify_fallback
from evaluation.objective36.component import certify as certify_answer,selected as selected_fallback
from uc_christus.fixture_privacy import digest
from .component import resolve

def replay(report,trace,fallback_pairs):
    # Verify baseline trace/report and reproduce all historical decisions first.
    historical=verify_primary(report,trace)
    notes={r["id"]:r["texto_clinico"] for r in inputs()}
    refs=labels();entries={r["id"]:r for r in trace["rows"]}
    primary_rows={r["id"]:r for r in report["rows"]}
    answers={}
    for meta,raw in fallback_pairs:
        verify_fallback(meta,raw)  # integrity; never select on score or correct label
        c=selected_fallback(meta["scope"])
        r=certify_answer(c["texto_clinico"],raw["proposal"])
        if r!=meta.get("result") or r!=raw.get("certification") or raw["note_sha256"] in answers:
            raise ValueError("historical_or_duplicate_fallback")
        answers[raw["note_sha256"]]=raw["proposal"]
    consulted=[]
    def reader(note):
        h=digest(note);consulted.append(h)
        if h not in answers:raise ControlledFailure("no_recorded_fallback")
        return answers[h]
    rows=[];total=before_ok=after_ok=fields_before=fields_after=fields_total=0
    for row in historical["rows"]:
        key=row["id"];note=notes[key];ref=refs[key];comparable=ref["resultado_esperado"]!="entrada_invalida"
        if not note:
            before=after="entrada_invalida";bfields=afields={};audit=dict(mechanism="empty_blocked",fallback_attempts=0)
        else:
            e=entries[key]
            if e.get("state")!="captured":raise ValueError("primary_trace_incomplete")
            b,a,audit=resolve(note,e["proposal"],reader)
            before,after=b.result,a.result
            bfields={d.code:d.status for d in b.criteria};afields={d.code:d.status for d in a.criteria}
            if before!=primary_rows[key]["actual"] or bfields!=primary_rows[key]["criteria"]:
                raise ValueError("historical_primary_mismatch")
            if any(bfields[k]!=afields[k] for k in bfields if k!="otro_estudio"):
                raise ValueError("unexpected_non_target_change")
        if comparable:
            total+=1
            expected={k:allowed_status(k,v["resultado"]) for k,v in ref["criterios"].items()}
            before_ok+=int(bfields["otro_estudio"] in expected["otro_estudio"])
            after_ok+=int(afields["otro_estudio"] in expected["otro_estudio"])
            fields_total+=len(expected)
            fields_before+=sum(bfields[k] in expected[k] for k in expected)
            fields_after+=sum(afields[k] in expected[k] for k in expected)
        rows.append(dict(id=key,before=before,after=after,other_before=bfields.get("otro_estudio"),other_after=afields.get("otro_estudio"),
                         expected=ref["resultado_esperado"],audit=audit))
    return dict(source_run_id=trace["run_id"],source_commit=trace.get("source_commit"),
                summary=dict(selected=len(rows),comparable=total,other_before_correct=before_ok,
                other_after_correct=after_ok,criteria_total=fields_total,criteria_before_correct=fields_before,
                criteria_after_correct=fields_after,classification_before_correct=sum(r["before"]==r["expected"] for r in rows),
                classification_after_correct=sum(r["after"]==r["expected"] for r in rows),
                fallback_activations=len(consulted),recorded_proposals_available=len(answers),
                recorded_proposals_used=sum(h in answers for h in consulted),new_api_attempts=0),
                rows=rows)

def main():
    p=argparse.ArgumentParser()
    for k in ("input","trace","output"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--fallback",nargs=2,action="append",type=Path,required=True,metavar=("METRICS","TRACE"))
    a=p.parse_args();paths=[a.input,a.trace]+[f for pair in a.fallback for f in pair]
    if a.output.resolve() in {f.resolve() for f in paths}:p.error("distinct output required")
    raw=[f.read_bytes() for f in paths]
    result=replay(json.loads(raw[0]),json.loads(raw[1]),[(json.loads(raw[i]),json.loads(raw[i+1])) for i in range(2,len(raw),2)])
    result["input_sha256"]=[hashlib.sha256(v).hexdigest() for v in raw]
    save(a.output,result);print("REPLAY "+json.dumps(result["summary"]))
if __name__=="__main__":main()
