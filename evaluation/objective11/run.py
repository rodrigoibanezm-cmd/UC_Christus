"""Local privacy evaluation, using offsets rather than substring-only leakage checks."""
import argparse
import collections
import csv
import json
from pathlib import Path
from uc_christus.privacy import PrivacyBlocked, sanitize, VERSION

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def spans(raw, values):
    result = []
    for value in values:
        if not value or raw.count(value) != 1:
            raise ValueError("invalid_or_nonunique_annotation")
        start = raw.index(value)
        result.append((start, start + len(value)))
    return result


def evaluate(case):
    raw = case["raw"]
    secrets = spans(raw, case["secrets"])
    clinical = spans(raw, case["clinical"])
    try:
        safe = sanitize(raw)
        payload = safe.external_payload()
        if payload != {"text": safe.text}:
            raise AssertionError("invalid_payload")
        ranges = [(r.original_start, r.original_end) for r in safe.ranges]
        assert all(safe.evidence(r.safe_start, r.safe_end) == raw[r.original_start:r.original_end]
                   for r in safe.ranges), "literal_evidence_failure"
        # Any overlap, including partial survival of an annotated identifier.
        leaked = sum(any(a < end and start < b for a, b in ranges) for start, end in secrets)
        lost = sum(not any(a <= start < end <= b for a, b in ranges) for start, end in clinical)
        # A second literal check protects against reintroduced data or detached ranges.
        for value in case["secrets"]:
            if value in payload["text"] and not leaked:
                raise AssertionError("unmapped_sensitive_text")
        admitted = True
        reason = None
    except PrivacyBlocked as error:
        admitted, leaked, lost = False, 0, 0
        reason = error.reason
    return {
        "id":case["id"], "origin":case["origin"], "admitted":admitted, "reason":reason,
        "annotated_sensitive":len(secrets), "annotated_clinical":len(clinical),
        "sensitive_spans_retained":leaked, "clinical_spans_lost_admitted":lost,
        "sensitive_spans_blocked":len(secrets) if not admitted else 0,
        "clinical_spans_blocked":len(clinical) if not admitted else 0,
        "unnecessary_block":int(not admitted and case["expected"] == "admit"),
        "required_block_missed":int(admitted and case["expected"] == "block"),
        "expected_admit":int(case["expected"] == "admit"),
    }


def original_cases():
    with (ROOT / "data/original/notas_clinicas.csv").open(encoding="utf-8-sig", newline="") as src:
        for row in csv.DictReader(src):
            raw = row["texto"]
            clinical, marker, private = raw.partition("Datos de contacto:")
            secrets = []
            if marker:
                name, _, value = private.strip().partition(",")
                _, _, identifier = value.strip().partition(" ")
                secrets = [name.strip(), identifier.rstrip(".")]
            yield {"id":row["nota_id"],"origin":"challenge_source", "raw":raw,
                   "secrets":secrets, "clinical":[clinical.rstrip()], "expected":"admit"}


def summarize(rows):
    keys = ("annotated_sensitive","annotated_clinical","sensitive_spans_retained",
            "clinical_spans_lost_admitted","sensitive_spans_blocked","clinical_spans_blocked",
            "unnecessary_block","required_block_missed","expected_admit")
    counts = {key:sum(row[key] for row in rows) for key in keys}
    counts.update(cases=len(rows), admitted=sum(row["admitted"] for row in rows))
    counts["blocked"] = counts["cases"] - counts["admitted"]
    counts["sensitive_spans_admitted"] = counts["annotated_sensitive"] - counts["sensitive_spans_blocked"]
    counts["sensitive_spans_removed_admitted"] = counts["sensitive_spans_admitted"] - counts["sensitive_spans_retained"]
    counts["clinical_spans_admitted"] = counts["annotated_clinical"] - counts["clinical_spans_blocked"]
    return counts


def main(output, external=None):
    cases = [*original_cases(), *json.loads((HERE / "cases.json").read_text(encoding="utf-8"))]
    cases.extend(json.loads((HERE / "followup_cases.json").read_text(encoding="utf-8")))
    if external is not None:
        cohort = json.loads(external.read_text(encoding="utf-8"))
        # Origin is a declaration, not proof of independence. External reviewer
        # controls the file separately; runtime does not consume it.
        if not cohort or any(c["origin"] != "external_declared" for c in cohort):
            raise ValueError("invalid_external_cohort")
        cases.extend(cohort)
    if len({c["id"] for c in cases}) != len(cases):
        raise ValueError("duplicate_case_id")
    results = [evaluate(c) for c in cases]
    groups = {origin:summarize([r for r in results if r["origin"]==origin])
              for origin in sorted({r["origin"] for r in results})}
    report = {"version":VERSION,"groups":groups,"total":summarize(results), "cases":results,
              "external_calls":0,"independence_verified":False}
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n",encoding="utf-8")
    print("OBJECTIVE11_SUMMARY",json.dumps({"groups":groups,"total":report["total"]},ensure_ascii=False))
    assert report["total"]["sensitive_spans_retained"] == 0, "privacy_leak"
    assert report["total"]["clinical_spans_lost_admitted"] == 0, "improper_removal"
    assert report["total"]["required_block_missed"] == 0, "required_block_missed"


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,default=Path("objective11-results.json"))
    p.add_argument("--external",type=Path)
    args=p.parse_args()
    main(args.output,args.external)
