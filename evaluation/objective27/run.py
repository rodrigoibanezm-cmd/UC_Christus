"""Official synthetic benchmark; deterministic removal of the explicit contact suffix."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
from time import monotonic

from evaluation.objective25.run import (
    Gemini, MODEL, ControlledFailure, _generation_body, score, summarize, save,
)

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "original"
NOTES_SHA = "66820543a730d5d15b6eb99ee32b05ff32adb398699219b7e0dbfca2db15c25c"
LABELS_SHA = "0a1d52e7dd3af0be781fa5aebb1b2a81a23cdfbed7c6cbc9190658176af4b9c2"
MANIFEST = Path(__file__).with_name("approved_sha256.json")
MANIFEST_SHA = "75a6349bde52d3792def76e0b53260414baa8f520a0f5def361beb6fbf4883e4"
VERSION = "objective27-gemini-official-v1"
CONTACT = "Datos de contacto:"


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def approved():
    raw=MANIFEST.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=MANIFEST_SHA:
        raise ControlledFailure("approval_manifest_modified")
    pairs=json.loads(raw)
    if (type(pairs) is not dict or len(pairs)!=30 or len(set(pairs.values()))!=30
            or any(type(x) is not str or len(x)!=64 or any(c not in "0123456789abcdef" for c in x)
                   for x in pairs.values())):
        raise ControlledFailure("invalid_approval_manifest")
    return pairs


def redact(note):
    if type(note) is not str or not 1<=len(note)<=16000 or note.count(CONTACT)>1:
        raise ControlledFailure("invalid_note")
    # Explicit source-specific terminal field, not a generic free-text anonymizer.
    # No paraphrasing: the retained text is a literal prefix of the original.
    prefix,marker,suffix=note.partition(CONTACT)
    if marker and (not prefix.strip() or not suffix.strip()
                   or "\n" in suffix or "\r" in suffix):
        raise ControlledFailure("ambiguous_contact_section")
    return prefix.rstrip(),bool(marker)


def raw_rows(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=expected:
        raise ControlledFailure("source_hash_mismatch")
    with path.open(encoding="utf-8-sig",newline="") as stream:
        return list(csv.DictReader(stream))


def cohort():
    notes=raw_rows(DATA/"notas_clinicas.csv",NOTES_SHA)
    labels=raw_rows(DATA/"etiquetas.csv",LABELS_SHA)
    approved_hash=approved()
    if len(notes)!=60 or len(labels)!=30 or len({n["nota_id"] for n in notes})!=60:
        raise ControlledFailure("invalid_cohort")
    sanitized={}
    removed=0
    for n in notes:
        clean,had_contact=redact(n["texto"])
        removed+=had_contact
        if not n["texto"].startswith(clean) or CONTACT in clean:
            raise ControlledFailure("invalid_redaction")
        sanitized[n["nota_id"]]=(clean,had_contact)
    if removed!=10 or set(approved_hash)!={l["nota_id"] for l in labels}:
        raise ControlledFailure("unexpected_contact_or_label_count")
    cases=[]
    for l in labels:
        key=l["nota_id"]
        clean,had_contact=sanitized[key]
        if digest(clean)!=approved_hash[key]:
            raise ControlledFailure("unapproved_fixture")
        cases.append(dict(id=key,raw=clean,contact_removed=had_contact,
            expected_result=l["resultado"],criteria={k:{"status":v} for k,v in l.items()
                                                  if k not in ("nota_id","resultado")}))
    if sum(c["contact_removed"] for c in cases)!=5:
        raise ControlledFailure("unexpected_labeled_contact_count")
    return cases


def request_body(note):
    if type(note) is not str or digest(note) not in approved().values():
        raise ControlledFailure("external_payload_blocked")
    return _generation_body(note)


class OfficialGemini(Gemini):
    request_body=staticmethod(request_body)


def main():
    from psycopg import connect
    from evaluation.objective25.journal import Journal
    class OfficialJournal(Journal):
        experiment=VERSION
    p=argparse.ArgumentParser()
    p.add_argument("--scope",choices=("one","full"),default="one")
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    cases=cohort()
    # Exercise local contact removal in the first paid test.
    selected=[next(c for c in cases if c["contact_removed"])] if a.scope=="one" else cases
    model=OfficialGemini(os.environ.get("GEMINI_API_KEY"))
    rows=[]; start=monotonic()
    def report():
        summary=summarize(rows,len(selected),monotonic()-start)
        summary["contact_cases_evaluated"]=sum(r["contact_removed"] and r["status"]=="evaluated" for r in rows)
        summary["contact_sections_removed_offline"]=10
        summary["matrix"]={x:{y:sum(r.get("expected")==x and r.get("actual")==y for r in rows)
                              for y in ("candidato","no_candidato","revisar")}
                           for x in ("candidato","no_candidato","revisar")}
        return dict(model=MODEL,version=VERSION,scope=a.scope,api_attempts=model.attempts,
                    notes_sha256=NOTES_SHA,labels_sha256=LABELS_SHA,summary=summary,rows=rows)
    save(a.output,report())
    with connect(autocommit=True) as conn:
        conn.execute("SET ROLE uc_runtime")
        for case in selected:
            request_body(case["raw"])  # Verify before creating paid attempt.
            audit=OfficialJournal(conn); audit.begin()
            tick=monotonic(); before=model.attempts
            try:
                row=score(case,model.infer(case["raw"]))
            except ControlledFailure as exc:
                row=dict(status="technical_failure",reason=str(exc))
            except Exception:
                row=dict(status="technical_failure",reason="diagnostic_failure")
            row.update(id=case["id"],run_id=str(audit.run_id),contact_removed=case["contact_removed"],
                       usage=model.last_usage,api_attempts=model.attempts-before,
                       seconds=round(monotonic()-tick,3))
            audit.finish(row)
            rows.append(row); save(a.output,report()); print(json.dumps(row),flush=True)
            if row["status"]!="evaluated":
                break
    final=report(); save(a.output,final)
    print("SUMMARY "+json.dumps(final["summary"]),flush=True)
    return 0 if final["summary"]["gate_pass"] else 1


if __name__=="__main__":
    try:
        raise SystemExit(main())
    except Exception:
        print("objective27_technical_failure",flush=True)
        raise SystemExit(1) from None
