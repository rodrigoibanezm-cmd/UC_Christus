import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from evaluation.objective25.run import ControlledFailure
from uc_christus.renal_measurement import evaluate,certify
from .run import request_body,selected,run,VFGGemini,bounded
from .score import references,field_scores,score
from .replay import replay


def proposal(ref):
    return {"vfg":dict(state="missing" if ref["state"]=="missing" else "conflicting" if ref["state"]=="conflicting" else "observed",
                       measurements=ref["measurements"],evidence=ref["evidence"])}


def observed(q,u,quote):
    return dict(state="observed",measurements=[dict(quantity=q,unit=u)],evidence=[quote])


class VFGTests(unittest.TestCase):
    def test_all_frozen_proposals(self):
        for scope in ("original50","border30"):
            refs=references(scope)
            for case in selected(scope):
                note=case["texto_clinico"];ref=refs[case["id"]]["vfg"]
                result=evaluate(note,proposal(ref))["vfg"]
                with self.subTest(id=case["id"]):
                    self.assertTrue(all(field_scores(note,ref,result).values()),result)

    def test_no_truncated_sign_decimal_unit_or_bound(self):
        for note,q,u in [
            ("VFG -15 mL/min","15","mL/min"),
            ("VFG −15 mL/min","15","mL/min"),
            ("VFG - 15 mL/min","15","mL/min"),
            ("VFG 29,9 mL/min","9","mL/min"),
            ("VFG 29.9 mL/min","29","mL/min"),
            ("VFG <30 mL/min","30","mL/min"),
            ("VFG ≈30 mL/min","30","mL/min"),
            ("VFG 30 mL/min/1,73 m²","30","mL/min"),
            ("VFG 30 mL/min","30",None),
            ("VFG 30 mg/dL","30",None),
            ("VFG 30 mL/min","30","mg/dL"),
            ("VFG 3e1 mL/min","1","mL/min"),
        ]:
            with self.subTest(note=note,q=q,u=u):
                self.assertEqual(certify(note,observed(q,u,note))["state"],"rejected")
        # Evidence cannot hide an indexed suffix outside its boundary.
        self.assertEqual(certify("VFG 30 mL/min/1,73 m²",observed("30","mL/min","VFG 30 mL/min"))["state"],"rejected")

    def test_invalid_missing_and_conflicting_are_not_exclusion(self):
        for note,q,u,state in [
            ("VFG -15 mL/min","-15","mL/min","invalid"),
            ("VFG - 15 mL/min","- 15","mL/min","invalid"),
            ("VFG -0 mL/min","-0","mL/min","invalid"),
            ("VFG 29.9","29.9",None,"unit_missing"),
            ("VFG 29 mg/dL","29","mg/dL","unit_incompatible"),
            ("VFG <=30 mL/min","<=30","mL/min","invalid"),
        ]:
            actual=evaluate(note,{"vfg":observed(q,u,note)})["vfg"]
            self.assertEqual(actual["state"],state)
            self.assertEqual(actual["decision"],"sin_info")
        note="VFG 30 mL/min y VFG 30,0 mL/min"
        p=dict(state="conflicting",measurements=[dict(quantity="30",unit="mL/min"),dict(quantity="30,0",unit="mL/min")],evidence=[note])
        self.assertEqual(certify(note,p)["reason"],"conflict_not_supported")

    def test_trace_replay(self):
        for scope in ("original50","border30"):
            refs=references(scope)
            proposals={c["texto_clinico"]:proposal(refs[c["id"]]["vfg"]) for c in selected(scope)}
            class Fake:
                attempts=0
                last_usage=None
                def infer(self,note):
                    request_body(note)
                    self.attempts+=1
                    self.last_usage={"estimated_usd":"0"}
                    return proposals[note]
            with tempfile.TemporaryDirectory() as tmp,patch("builtins.print"):
                p=Path(tmp)/"metrics.json";t=Path(tmp)/"trace.json"
                provider=Fake()
                report=run(scope,provider,p,trace_path=t)
                trace=json.loads(t.read_text());result=score(report)
                self.assertTrue(result["summary"]["gate_pass"],result["summary"])
                self.assertEqual(result["summary"]["api_attempts"],49 if scope=="original50" else 30)
                self.assertEqual(score(replay(report,trace)),result)
                self.assertEqual(replay(report,trace)["replay"]["new_api_attempts"],0)
                self.assertEqual(t.stat().st_mode & 0o777,0o600)
                self.assertEqual(trace["rows"][0]["proposal"],proposals[selected(scope)[0]["texto_clinico"]])
                self.assertNotIn("proposal",report["rows"][0])
                trace["rows"][0]["proposal"]["vfg"]["state"]="missing"
                with self.assertRaisesRegex(ValueError,"trace_proposal_mismatch"):replay(report,trace)
        self.assertFalse(bounded({"arbitrary_payload":"do not retain"}))

    def test_payload_only_vfg_and_closed_corpora(self):
        for scope in ("original50","border30"):
            for c in selected(scope):
                if not c["texto_clinico"]:continue
                req=request_body(c["texto_clinico"])
                self.assertEqual(set(req["generationConfig"]["responseJsonSchema"]["properties"]),{"vfg"})
                self.assertEqual(req["contents"][0]["parts"][0]["text"],c["texto_clinico"])
        with patch("evaluation.objective25.run.build_opener") as network:
            p=VFGGemini("fake")
            for n in ("","VFG 30 mL/min no aprobada"):
                with self.assertRaises(ControlledFailure):p.infer(n)
            network.assert_not_called()
            self.assertEqual(p.attempts,0)


if __name__=="__main__":unittest.main()
