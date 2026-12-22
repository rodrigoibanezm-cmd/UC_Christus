import unittest
from collections import Counter
from unittest.mock import patch

from evaluation.objective25.run import FIELDS, ControlledFailure, _generation_body
from evaluation.objective28.interpreter import FixtureInterpreter
from evaluation.objective28.test_run import FakeProvider
from uc_christus.fixture_privacy import sanitize_fixture, authorize_clean, is_approved_fingerprint, approved, digest
from uc_christus.projection import PrivacyBlocked
from .cohort import inputs, labels, allowed_status, NOTES_SHA
from .run import IndependentGemini, request_body
from .score import evaluate


class Tests(unittest.TestCase):
    def test_frozen_cohort(self):
        self.assertEqual(len(inputs()), 50)
        self.assertEqual(Counter(r["resultado_esperado"] for r in labels().values()),
                         dict(candidato=9, no_candidato=10, revisar=25, entrada_invalida=6))

    def test_payload_and_identity(self):
        for r in inputs():
            raw = r["texto_clinico"]
            if not raw:
                with self.assertRaises(PrivacyBlocked):
                    sanitize_fixture(raw)
                with self.assertRaises(ControlledFailure):
                    request_body(raw)
            else:
                self.assertEqual(sanitize_fixture(raw).text, raw)
                self.assertEqual(request_body(raw), _generation_body(raw))
                self.assertEqual(request_body(raw)["contents"][0]["parts"], [{"text": raw}])
                with self.assertRaises(PrivacyBlocked):
                    sanitize_fixture(raw + " ")

    def test_shared_audit_fingerprint_gate(self):
        self.assertTrue(all(is_approved_fingerprint(h) for h in approved().values()))
        for row in inputs():
            self.assertEqual(is_approved_fingerprint(digest(row["texto_clinico"])), bool(row["texto_clinico"]))
            self.assertFalse(is_approved_fingerprint(digest(row["texto_clinico"] + " ")))
        self.assertFalse(is_approved_fingerprint(None))
        self.assertFalse(is_approved_fingerprint("0" * 64))

    def test_no_network_for_unapproved(self):
        p = IndependentGemini("fake")
        with patch("evaluation.objective25.run.build_opener") as opener:
            with self.assertRaises(ControlledFailure):
                p.infer("unapproved")
            opener.assert_not_called()
        self.assertEqual(p.attempts, 0)

    def test_same_interpreter_abstains(self):
        output = {k: dict(state="missing", value=None, evidence=[], source_concept="unknown",
                          basis="uncertain", quantity=None, unit=None) for k in FIELDS}
        fake = FakeProvider(output)
        facts, usage = FixtureInterpreter(fake).interpret(inputs()[0]["texto_clinico"])
        self.assertEqual(len(facts), 9)
        self.assertTrue(all(f.state == "missing" for f in facts))
        self.assertEqual(fake.attempts, 1)

    def test_normalization(self):
        self.assertEqual(allowed_status("renal", "cumple"), ("no_cumple",))
        self.assertEqual(allowed_status("insulina", "no_cumple"), ("cumple",))
        self.assertEqual(allowed_status("embarazo", "cumple"), ("no_cumple", "no_aplica"))
        self.assertEqual(allowed_status("edad", "cumple"), ("cumple",))
        self.assertEqual(allowed_status("edad", "dato_invalido"), ("sin_info",))

    def test_scoring_keeps_invalid_and_missing_distinct(self):
        refs = labels()
        keys = ["EST01-050", "EST01-029", "EST01-016"]
        report = dict(scope="full", selected=keys, notes_sha256=NOTES_SHA, api_attempts=0, seconds=0,
                      rows=[dict(id=keys[0], actual="entrada_invalida", status="bloqueado_privacidad",
                                 p3_valid=True, api_attempts=0)])
        result = evaluate(report, refs)["summary"]
        self.assertEqual(result["criteria_total"], 7)
        self.assertEqual(result["correct"], 1)
        self.assertEqual(result["matrix"]["entrada_invalida"]["not_executed"], 1)
        self.assertFalse(result["gate_pass"])


if __name__ == "__main__":
    unittest.main()
