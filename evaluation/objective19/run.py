"""Repeat the actual check, then ask Qwen about its actual error in the same history."""
import argparse
import json
from pathlib import Path
from time import monotonic
from evaluation.objective14.semantic import call_local, object_schema, ControlledFailure, VALUES, QUOTES
from evaluation.objective15.checklist import EXTRACT, QUESTIONS
from evaluation.objective17.trace import FOUNDATION_PROMPT, FOUNDATIONS

ROOT=Path(__file__).resolve().parents[2]
CASE_ID="EST01-IB-032"
SYSTEM=EXTRACT+"Lee la pregunta en el campo question."+FOUNDATION_PROMPT
FIRST_SCHEMA=object_schema({"value":{"anyOf":[{"type":"null"},VALUES["other_study"]]},
                            "evidence":QUOTES,"foundation":{"enum":list(FOUNDATIONS)}})
FOLLOWUP_SCHEMA=object_schema({"diagnosis":{"type":"string"},"proposed_question":{"type":"string"}})

def diagnostic(case, infer=call_local, progress=lambda data:None):
    if case["id"]!=CASE_ID or case.get("secrets")!=[]:
        raise ControlledFailure("not_clean_synthetic_fixture")
    request={"note":case["raw"],"question":QUESTIONS["other_study"]}
    first=infer(SYSTEM,request,FIRST_SCHEMA)
    expected={"status":"none_reported"}
    record={"case_id":CASE_ID,"calls":1,"first_response":first,"expected":expected}
    if type(first) is dict and first.get("value")==expected:
        record["status"]="first_correct"
        progress(record)
        return record
    record["status"]="first_incorrect"
    progress(record)
    # Continue with the actual assistant answer, never a fabricated previous error.
    history=[{"role":"user","content":json.dumps(request,ensure_ascii=False)},
             {"role":"assistant","content":json.dumps(first,ensure_ascii=False)}]
    followup={"instruction":"Tu respuesta anterior fue incorrecta. La respuesta correcta es la siguiente. "
                           "¿Por qué no encontraste este dato en la nota? ¿Cómo debería formularse la pregunta "
                           "para que lo encuentres? Explica brevemente y propone una pregunta mejor, "
                           "sin cambiar las opciones ni incorporar ejemplos de esta ficha.",
              "correct_answer":{"value":expected,"evidence":case["criteria"]["otro_estudio"]["evidence"]}}
    record["calls"]=2
    progress(record)
    reply=infer(SYSTEM,followup,FOLLOWUP_SCHEMA,history=history)
    record.update(status="diagnostic_only",response=reply)
    progress(record)
    return record

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    args=p.parse_args()
    case=next(c for c in json.loads((ROOT/"evaluation/objective13_blind/cases.json").read_text()) if c["id"]==CASE_ID)
    start=monotonic()
    latest={}
    def progress(data):
        latest.update(data,seconds=round(monotonic()-start,1))
        args.output.write_text(json.dumps(latest,ensure_ascii=False,indent=2)+"\n")
        print(json.dumps(latest,ensure_ascii=False),flush=True)
    try:
        diagnostic(case,progress=progress)
    except ControlledFailure as e:
        progress({"status":"rejected","reason":str(e)})
        raise SystemExit(1) from None

if __name__=="__main__":
    main()
