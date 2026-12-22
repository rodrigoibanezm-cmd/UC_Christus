"""Offline diagnostic only; annotations never enter the detector."""
import argparse
import contextlib
import hashlib
import json
import os
from pathlib import Path
import resource
import time
import traceback

MODEL = "fastino/gliner2-privacy-filter-PII-multi"
REVISION = "bb79244e189b0b5ae62b0abe00922b5931800864"
WEIGHTS_SHA = "0280f6f39f6012da50b6640bad438d9b7e763a1b0102094115d1b710c4dd79b6"
COHORT_SHA = "975f37e46adb20a708be84762e648cf3ce0c5b7fa417a26e54efeb7c8beb7f19"
# Semantic categories, not corpus-specific words or values.
LABELS = ("person", "full_name", "first_name", "middle_name", "last_name",
          "date_of_birth", "email", "phone_number", "address", "street_address",
          "city", "postal_code", "government_id", "national_id_number",
          "tax_id", "tax_number", "passport_number", "license_number",
          "account_number", "account_id", "sensitive_account_id", "username",
          "medical_record_number", "patient_identifier", "organization")
THRESHOLD = 0.5
COHORT = Path(__file__).resolve().parents[1] / "objective13_blind" / "cases.json"


def occurrences(raw, fragments):
    for fragment in fragments:
        if not isinstance(fragment, str) or not fragment:
            raise ValueError("invalid_annotation")
        start = raw.find(fragment)
        if start < 0:
            raise ValueError("missing_annotation")
        positions = set()
        while start >= 0:
            positions.update(range(start, start + len(fragment)))
            start = raw.find(fragment, start + 1)
        yield positions


def mask_positions(raw, result):
    if not isinstance(result, dict) or not isinstance(result.get("entities"), dict):
        raise ValueError("invalid_result")
    positions = set()
    for label, spans in result["entities"].items():
        if label not in LABELS or not isinstance(spans, list):
            raise ValueError("invalid_label")
        for span in spans:
            start, end = span["start"], span["end"]
            if (type(start) is not int or type(end) is not int
                    or not 0 <= start < end <= len(raw)
                    or raw[start:end] != span["text"]):
                raise ValueError("invalid_span")
            positions.update(range(start, end))
    return positions


def score(case, result):
    raw = case["raw"]
    covered = mask_positions(raw, result)
    secrets = list(occurrences(raw, case["secrets"]))
    clinical = list(occurrences(raw, case["clinical"]))
    # Character-level mask preserves offsets and never exports text.
    secret_union = set().union(*secrets)
    full = sum(p <= covered for p in secrets)
    partial = sum(bool(p & covered) and not p <= covered for p in secrets)
    lost = sum(bool(p & covered) for p in clinical)
    return dict(id=case["id"], secrets=len(secrets), fully_masked=full,
                partially_masked=partial, missed=len(secrets)-full-partial,
                clinical=len(clinical), clinical_damaged=lost,
                masked_chars=len(covered),
                chars_outside_annotations=len(covered-secret_union),
                clean_modified=int(not secrets and bool(covered)))


def save(output, report):
    tmp = output.with_suffix(".tmp")
    tmp.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    tmp.replace(output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--scope", choices=("one", "full"), default="one")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    started = time.monotonic()
    report = dict(model=MODEL, revision=REVISION, weights_sha256=WEIGHTS_SHA,
                  threshold=THRESHOLD, labels=LABELS, scope=args.scope,
                  corpus_sha256=COHORT_SHA, cases=[], status="running",
                  external_api_calls=0)
    save(args.output, report)
    stage = "verify_cohort"
    try:
        data = COHORT.read_bytes()
        if hashlib.sha256(data).hexdigest() != COHORT_SHA:
            raise ValueError("cohort_modified")
        cases = json.loads(data)
        if (len(cases), sum(len(c["secrets"]) for c in cases),
                sum(len(c["clinical"]) for c in cases)) != (40, 90, 231):
            raise ValueError("cohort_shape")
        selected = cases[:1] if args.scope == "one" else cases
        report["expected_cases"] = len(selected)
        stage = "load_public_model"
        # Prevent model/library diagnostics from including note text.
        with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            import torch
            from gliner2 import GLiNER2
            torch.set_num_threads(4)
            model = GLiNER2.from_pretrained(str(args.model_dir), map_location="cpu")
            model.eval()
        report["load_seconds"] = round(time.monotonic()-started, 3)
        save(args.output, report)
        for case in selected:
            stage = "infer"
            tick = time.monotonic()
            with open(os.devnull, "w") as sink, contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink), torch.inference_mode():
                result = model.extract_entities(case["raw"], list(LABELS),
                                                threshold=THRESHOLD, include_spans=True)
            stage = "score"
            row = score(case, result)
            row["seconds"] = round(time.monotonic()-tick, 3)
            report["cases"].append(row)
            save(args.output, report)
            print(json.dumps(row), flush=True)
        fields = ("secrets", "fully_masked", "partially_masked", "missed",
                  "clinical", "clinical_damaged", "clean_modified")
        totals = {f: sum(r[f] for r in report["cases"]) for f in fields}
        report["totals"] = totals
        report["baseline_no_mask"] = dict(fully_masked=0, missed=totals["secrets"],
                                          clinical_damaged=0, clean_modified=0)
        passed = (totals["fully_masked"] == totals["secrets"]
                  and totals["clinical_damaged"] == 0 and totals["clean_modified"] == 0)
        report["status"] = "diagnostic_pass" if passed else "diagnostic_fail"
    except Exception as exc:
        report["status"] = "technical_failure"
        report["error_type"] = type(exc).__name__
        report["error_stage"] = stage
        report["error_frames"] = [
            {"file": Path(f.filename).name, "function": f.name, "line": f.lineno}
            for f in traceback.extract_tb(exc.__traceback__)[-8:]
        ]
    report["duration_seconds"] = round(time.monotonic()-started, 3)
    report["peak_rss_mib"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024, 1)
    save(args.output, report)
    print(json.dumps({k:v for k,v in report.items() if k != "cases"}), flush=True)
    return 0 if report["status"] == "diagnostic_pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
