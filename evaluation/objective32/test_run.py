import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from datetime import date

from evaluation.objective25.run import ControlledFailure
from uc_christus.temporal import FIELDS, evaluate, normalize, certify
from .run import request_body, selected, run, TemporalGemini
from .score import references, field_scores, score
from .replay import replay
from .trace import bounded

REF = date(2026,12,16)
MISSING = {"state":"missing","expression":None,"evidence":[]}


def fake_read(note, ref):
    if ref["state"] == "missing":
        return MISSING.copy()
    if ref["state"] == "conflicting":
        return dict(state="conflicting", expression=None, evidence=ref["evidence"])
    return dict(state="observed", expression=ref["expression"], evidence=[note])


class TemporalTests(unittest.TestCase):
    def test_every_frozen_case_with_known_proposals(self):
        for scope in ("original50", "border30"):
            refs = references(scope)
            for case in selected(scope):
                key, note = case["id"], case["texto_clinico"]
                expected = refs[key]["fields"]
                result = evaluate(note, {f:fake_read(note, expected[f]) for f in FIELDS})
                for f in FIELDS:
                    with self.subTest(case=key, field=f):
                        self.assertTrue(all(field_scores(note, expected[f], result[f]).values()), result[f])

    def test_request_only_two_temporal_fields_and_no_label(self):
        for scope in ("original50","border30"):
            for row in selected(scope):
                note = row["texto_clinico"]
                if not note:
                    with self.assertRaises(ControlledFailure):
                        request_body(note)
                    continue
                req = request_body(note)
                self.assertEqual(set(req["generationConfig"]["responseJsonSchema"]["properties"]), set(FIELDS))
                self.assertEqual(req["contents"], [{"role":"user","parts":[{"text":note}]}])
                self.assertNotIn("criteria", req["generationConfig"]["responseJsonSchema"]["properties"])
        for unknown in ("", "E11 desde 2022, nota no aprobada", selected("border30")[0]["texto_clinico"] + " "):
            with self.assertRaises(ControlledFailure):
                request_body(unknown)

    def test_signed_truncated_invented_or_nonliteral_date(self):
        for note, expr, evidence in [
            ("E11 desde 2026-02-30","2026","E11 desde 2026"),
            ("E11 desde 2026-02-30","2026-02","E11 desde 2026-02"),
            ("E11 desde -2020","2020","E11 desde -2020"),
            ("E11 hace más de 2 años","2 años","E11 hace más de 2 años"),
            ("E11 hace aproximadamente 1 año","1 año","E11 hace aproximadamente 1 año"),
            ("E11 desde 2020","2021","E11 desde 2021"),
            ("E11 desde 2020","2020","2020"),
        ]:
            with self.subTest(note=note,expr=expr):
                self.assertEqual(certify(note,dict(state="observed",expression=expr,evidence=[evidence]),REF)["state"],"rejected")

    def test_calendar_and_relative(self):
        self.assertEqual(normalize("hace 1 mes", date(2024,3,31)).json(),["2024-02-29"]*2)
        self.assertEqual(normalize("ayer",REF).json(),["2026-12-15"]*2)
        self.assertEqual(normalize("al menos 1 año",REF).json(),["0001-01-01","2025-12-16"])
        for expr in ("2025-02-29","2026-00","31/04/2025","hace 1000000 años","hace menos de 0 días"):
            if expr == "hace menos de 0 días":
                self.assertEqual(certify("E11 "+expr,dict(state="observed",expression=expr,evidence=["E11 "+expr]),REF)["state"],"invalid")
            else:
                with self.assertRaises((ValueError,OverflowError)):
                    normalize(expr,REF)

    def test_isolation(self):
        note="DM2 desde 2020."
        result=evaluate(note,{FIELDS[0]:dict(state="observed",expression="2020",evidence=[note]),FIELDS[1]:{}})
        self.assertEqual(result[FIELDS[0]]["decision"],"cumple")
        self.assertEqual(result[FIELDS[1]]["state"],"rejected")

    def test_fake_provider_end_to_end_both_scopes(self):
        for scope in ("original50","border30"):
            refs=references(scope)
            proposals={r["texto_clinico"]:{f:fake_read(r["texto_clinico"],refs[r["id"]]["fields"][f]) for f in FIELDS}
                       for r in selected(scope)}
            class Fake:
                attempts=0
                last_usage=None
                def infer(self,note):
                    request_body(note)
                    self.attempts+=1
                    self.last_usage={"estimated_usd":"0"}
                    return proposals[note]
            with tempfile.TemporaryDirectory() as tmp, patch("builtins.print"):
                path=Path(tmp)/"report.json"
                trace_path=Path(tmp)/"trace.json"
                report=run(scope,Fake(),path,trace_path=trace_path)
                self.assertEqual(json.loads(path.read_text()),report)
                trace=json.loads(trace_path.read_text())
                self.assertEqual(len(trace["rows"]),len(report["rows"]))
                replayed=replay(report,trace)
                self.assertEqual(replayed["replay"]["new_api_attempts"],0)
                self.assertEqual(score(replayed),score(report))
                self.assertEqual(trace_path.stat().st_mode & 0o777,0o600)
                self.assertNotIn("proposal",report["rows"][0])
                summary=score(report)["summary"]
                self.assertTrue(summary["gate_pass"],summary)
                self.assertEqual(summary["api_attempts"],49 if scope=="original50" else 30)
                self.assertEqual(summary["fields_total"],100 if scope=="original50" else 60)

    def test_rejected_model_proposal_saved_and_replayed(self):
        note=selected("original50")[0]["texto_clinico"]
        proposal={FIELDS[0]:dict(state="observed",expression="desde 2020",
                                 evidence=["DM2 (E11) desde 2020"]), FIELDS[1]:MISSING}
        class Fake:
            attempts=0
            last_usage=None
            def infer(self, text):
                self.attempts+=1
                self.last_usage={"estimated_usd":"0"}
                return proposal
        with tempfile.TemporaryDirectory() as tmp, patch("builtins.print"):
            path=Path(tmp)/"metrics.json"
            trace_path=Path(tmp)/"trace.json"
            with patch("evaluation.objective32.run.selected",return_value=selected("original50")[:1]):
                report=run("original50",Fake(),path,trace_path=trace_path)
            trace=json.loads(trace_path.read_text())
            self.assertEqual(trace["rows"][0]["proposal"],proposal)
            self.assertEqual(report["rows"][0]["fields"][FIELDS[0]]["reason"],"expression_not_complete_or_ambiguous")
            self.assertEqual(replay(report,trace)["rows"],report["rows"])
            trace["rows"][0]["proposal"][FIELDS[0]]["expression"]="2020"
            with self.assertRaisesRegex(ValueError,"trace_proposal_mismatch"):
                replay(report,trace)
        self.assertFalse(bounded({"arbitrary_payload":"do not store"}))
        self.assertFalse(bounded({FIELDS[0]:{"expression":"x"*601}}))

    def test_specific_rejection_codes(self):
        note="DM2 (E11) desde 2020"
        for expression, evidence, code in [
            ("2020","DM2 desde 2020","nonliteral_evidence"),
            ("2020","2020","evidence_without_context"),
            ("2021",note,"expression_not_in_evidence"),
            ("desde 2020",note,"expression_not_complete_or_ambiguous"),
        ]:
            actual=certify(note,dict(state="observed",expression=expression,evidence=[evidence]),REF)
            self.assertEqual(actual["reason"],code)
            self.assertEqual(actual["state"],"rejected")

    def test_unapproved_before_network(self):
        with patch("evaluation.objective25.run.build_opener") as network:
            p=TemporalGemini("fake")
            with self.assertRaises(ControlledFailure):
                p.infer("unapproved")
            network.assert_not_called()
            self.assertEqual(p.attempts,0)


if __name__ == "__main__":
    unittest.main()
