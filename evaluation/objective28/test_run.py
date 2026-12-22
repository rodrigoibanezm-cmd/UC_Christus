import copy
import unittest
from evaluation.objective27.run import cohort,raw_rows,DATA,NOTES_SHA
from evaluation.objective28.interpreter import FixtureInterpreter
from uc_christus.fixture_privacy import sanitize_fixture, authorize_clean, verify_literal, VERSION
from uc_christus.projection import PrivacyBlocked
from evaluation.objective25.run import ControlledFailure, FIELDS


def fixture():
    case=next(c for c in cohort() if c["contact_removed"] and c["expected_result"]=="candidato")
    source=next(r for r in raw_rows(DATA/"notas_clinicas.csv",NOTES_SHA) if r["nota_id"]==case["id"])
    return case,source


def mock_reading():
    # Explicit mock for the first approved contact/candidate fixture (NOTA-035).
    result={k:dict(state="missing",value=None,evidence=[],source_concept="unknown",
                   basis="uncertain",quantity=None,unit=None) for k in FIELDS}
    def add(k,v,q,quantity=None,unit=None):
        result[k]=dict(state="accepted",value=v,evidence=[q],source_concept=k,
                       basis="direct",quantity=quantity,unit=unit)
    add("age",43,"Paciente hombre de 43 años")
    add("sex","1","Paciente hombre de 43 años")
    add("diagnosis_type","E11","Diabetes mellitus tipo 2 diagnosticada en noviembre de 2022")
    add("diagnosis_date",{"year":2022,"month":11,"precision":"month"},"Diabetes mellitus tipo 2 diagnosticada en noviembre de 2022")
    add("hba1c",7.9,"HbA1c 7,9 %","7,9","%")
    add("vfg",108,"VFG estimada 108 mL/min","108","mL/min")
    add("insulin_current",False,"No usa insulina")
    add("other_study",{"status":"ended","end":{"year":2025,"month":1,"precision":"month"}},"Participó en un estudio que terminó en enero de 2025")
    return result


class FakeProvider:
    def __init__(self,output):
        self.output=output; self.attempts=0; self.last_usage=None
    def infer(self,text):
        authorize_clean(text)
        self.attempts+=1
        self.last_usage={"estimated_usd":"0.00000000"}
        return copy.deepcopy(self.output)


class FixtureTests(unittest.TestCase):
    def test_fixture_approval_separate_and_frozen(self):
        cases={c["id"]:c for c in cohort()}
        for n in raw_rows(DATA/"notas_clinicas.csv",NOTES_SHA):
            if n["nota_id"] in cases:
                safe=sanitize_fixture(n["texto"])
                self.assertEqual(safe.text,cases[n["nota_id"]]["raw"])
                self.assertTrue(n["texto"].startswith(safe.text))
                self.assertNotIn("Datos de contacto:",safe.text)
            else:
                with self.assertRaises(PrivacyBlocked):
                    sanitize_fixture(n["texto"])
    def test_unapproved_changes(self):
        case,source=fixture()
        for text in (source["texto"]+" ",case["raw"]+" ",case["raw"],"arbitrary"):
            with self.assertRaises(PrivacyBlocked):
                sanitize_fixture(text)
    def test_evidence_literal(self):
        case,source=fixture()
        safe=sanitize_fixture(source["texto"])
        q="HbA1c 7,9 %";a=safe.text.index(q)
        verify_literal(VERSION,safe.text,a,a+len(q),q)
        with self.assertRaises(PrivacyBlocked):
            verify_literal(VERSION,safe.text,a,a+len(q),"fabricated")
    def test_mock_typed_facts(self):
        case,_=fixture()
        provider=FakeProvider(mock_reading())
        facts,usage=FixtureInterpreter(provider).interpret(case["raw"])
        self.assertEqual(len(facts),9)
        self.assertEqual(provider.attempts,1)
        self.assertTrue(all(f.source=="llm_extraction" for f in facts))
        self.assertEqual(facts[6].state,"missing")
        self.assertEqual(usage["estimated_usd"],"0.00000000")
    def test_reject_bad_output(self):
        case,_=fixture()
        bad=mock_reading();bad["hba1c"]["evidence"]=["invented"]
        with self.assertRaises(ControlledFailure):
            FixtureInterpreter(FakeProvider(bad)).interpret(case["raw"])
    def test_block_before_provider(self):
        provider=FakeProvider(mock_reading())
        with self.assertRaises(PrivacyBlocked):
            FixtureInterpreter(provider).interpret("unknown patient")
        self.assertEqual(provider.attempts,0)


if __name__=="__main__":
    unittest.main()
