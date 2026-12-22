import json
import unittest
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError
from evaluation.objective25.run import (
    cohort, request_body, load_cases, Gemini, MODEL, strict_json, ControlledFailure,
    FIELDS, score, usage_report, summarize,
)


def reading():
    out = {k: dict(state="missing", value=None, evidence=[], source_concept="unknown",
                   basis="uncertain", quantity=None, unit=None) for k in FIELDS}
    def add(k,v,q,quantity=None,unit=None):
        out[k] = dict(state="accepted",value=v,evidence=[q],source_concept=k,
                      basis="direct",quantity=quantity,unit=unit)
    add("age",63,"Hombre de 63 años")
    add("sex","1","Hombre de 63 años")
    add("diagnosis_type","E11","DM2 conocida hace 12 años")
    add("diagnosis_date",{"years_ago":12},"DM2 conocida hace 12 años")
    add("hba1c",9.1,"A1C: 9,1%","9,1","%")
    add("vfg",31,"FG estimado 31 mL/min","31","mL/min")
    add("insulin_current",False,"No recibe insulina")
    add("other_study",{"status":"none_reported"},"Sin participación en investigación clínica en los últimos 6 meses")
    return out


class GeminiDiagnostic(unittest.TestCase):
    def test_authorization(self):
        for case in load_cases():
            if case["secrets"]:
                with self.assertRaises(ControlledFailure):
                    request_body(case["raw"])
            else:
                body = request_body(case["raw"])
                self.assertEqual(body["contents"][0]["parts"][0]["text"],case["raw"])
                self.assertNotIn(case["id"],json.dumps(body))
        self.assertEqual(len(cohort()),10)
        with self.assertRaises(ControlledFailure):
            request_body(cohort()[0]["raw"]+" ")
    def test_block_before_transport(self):
        g=Gemini("test_not_a_real_key")
        with patch("evaluation.objective25.run.build_opener") as opener:
            with self.assertRaises(ControlledFailure):
                g.infer("arbitrary note")
            opener.assert_not_called()
        self.assertEqual(g.attempts,0)
    def test_mock_transport(self):
        g=Gemini("test_not_a_real_key")
        response={"candidates":[{"finishReason":"STOP","content":{"parts":[{"text":json.dumps(reading())}]}}],
                  "usageMetadata":{"promptTokenCount":1000,"candidatesTokenCount":500,"thoughtsTokenCount":100}}
        with patch("evaluation.objective25.run.build_opener") as opener:
            reader=opener.return_value.open.return_value.__enter__.return_value
            reader.read.return_value=json.dumps(response).encode()
            self.assertEqual(g.infer(cohort()[0]["raw"]),reading())
            request=opener.return_value.open.call_args.args[0]
            self.assertEqual(request.get_header("X-goog-api-key"),"test_not_a_real_key")
            self.assertNotIn("test_not_a_real_key",request.full_url)
            self.assertTrue(request.full_url.endswith(MODEL+":generateContent"))
            self.assertEqual(opener.return_value.open.call_count,1)
        self.assertEqual(g.attempts,1)
        self.assertIsNotNone(g.last_usage)
    def test_http_failure_is_fixed(self):
        g=Gemini("test_not_a_real_key")
        with patch("evaluation.objective25.run.build_opener") as opener:
            opener.return_value.open.side_effect=HTTPError("sensitive",429,"secret",{},None)
            with self.assertRaisesRegex(ControlledFailure,"^gemini_http_429$"):
                g.infer(cohort()[0]["raw"])
            self.assertEqual(opener.return_value.open.call_count,1)
        self.assertEqual(g.attempts,1)
    def test_json_strict(self):
        for value in ('{"a":1,"a":2}','{"a":NaN}'):
            with self.assertRaises(ControlledFailure):
                strict_json(value)
    def test_cost(self):
        response={"usageMetadata":{"promptTokenCount":1000,"candidatesTokenCount":500,"thoughtsTokenCount":100}}
        self.assertEqual(usage_report(response,"2026-12-22")["estimated_usd"],"0.00300000")
        self.assertEqual(usage_report(response,"2027-01-01")["estimated_usd"],"0.00600000")
        self.assertIsNone(usage_report({}))
    def test_p2_frozen(self):
        row=score(cohort()[0],reading())
        self.assertEqual(row["criteria_correct"],7)
        self.assertTrue(row["correct"])
        self.assertEqual(row["invalid_fields"],0)
        row.update(usage={"estimated_usd":"0.003"},journal_events=5,api_attempts=1)
        self.assertTrue(summarize([row],1,1)["gate_pass"])
        row["journal_events"]=4
        self.assertFalse(summarize([row],1,1)["gate_pass"])
    def test_invalid_value_or_quote(self):
        out=reading()
        out["vfg"]["value"]=99
        self.assertEqual(score(cohort()[0],out)["field_reasons"]["vfg"],"source_value_mismatch")
        out=reading()
        out["vfg"]["evidence"]=["invented"]
        with self.assertRaisesRegex(ControlledFailure,"invalid_literal"):
            score(cohort()[0],out)
    def test_relative_date_source(self):
        out=reading()
        out["diagnosis_date"]["value"]={"years_ago":15}
        with self.assertRaisesRegex(ControlledFailure,"invalid_relative_duration"):
            score(cohort()[0],out)


if __name__=="__main__":
    unittest.main()
