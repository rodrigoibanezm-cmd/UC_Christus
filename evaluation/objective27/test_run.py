import json
import unittest
from unittest.mock import patch
from evaluation.objective27.run import (
    cohort, request_body, redact, OfficialGemini, raw_rows, DATA, NOTES_SHA,
)
from evaluation.objective14.semantic import ControlledFailure
from evaluation.objective25.run import request_body as original_request_body


class OfficialBenchmark(unittest.TestCase):
    def test_frozen_cohort(self):
        cases=cohort()
        self.assertEqual(len(cases),30)
        self.assertEqual(sum(c["contact_removed"] for c in cases),5)
        self.assertEqual(sum(c["expected_result"]=="candidato" for c in cases),10)
        for c in cases:
            body=request_body(c["raw"])
            self.assertEqual(body["contents"][0]["parts"][0]["text"],c["raw"])
            self.assertNotIn(c["id"],json.dumps(body))
            self.assertNotIn("Datos de contacto:",c["raw"])
    def test_all_original_contacts_blocked(self):
        notes=raw_rows(DATA/"notas_clinicas.csv",NOTES_SHA)
        contacts=[n for n in notes if "Datos de contacto:" in n["texto"]]
        self.assertEqual(len(contacts),10)
        for n in contacts:
            clean,had_contact=redact(n["texto"])
            self.assertTrue(had_contact)
            self.assertTrue(n["texto"].startswith(clean))
            self.assertNotIn("Datos de contacto:",clean)
            with self.assertRaises(ControlledFailure):
                request_body(n["texto"])
    def test_unapproved_or_modified_blocked_before_transport(self):
        g=OfficialGemini("not_a_real_key")
        with patch("evaluation.objective25.run.build_opener") as opener:
            for text in ("unapproved",cohort()[0]["raw"]+" "):
                with self.assertRaises(ControlledFailure):
                    g.infer(text)
            opener.assert_not_called()
        self.assertEqual(g.attempts,0)
    def test_original_scope_still_closed(self):
        with self.assertRaises(ControlledFailure):
            original_request_body(cohort()[0]["raw"])
    def test_redaction_no_clinical_rewrite(self):
        text="HbA1c 8,4%. Datos de contacto: [FICTICIO]"
        self.assertEqual(redact(text),("HbA1c 8,4%.",True))
        with self.assertRaises(ControlledFailure):
            redact("Datos de contacto: [FICTICIO]\nHbA1c 8,4%")
    def test_unlabeled_cases_blocked(self):
        known={c["id"] for c in cohort()}
        for n in raw_rows(DATA/"notas_clinicas.csv",NOTES_SHA):
            if n["nota_id"] not in known:
                with self.assertRaises(ControlledFailure):
                    request_body(redact(n["texto"])[0])


if __name__=="__main__":
    unittest.main()
