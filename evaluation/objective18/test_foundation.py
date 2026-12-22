import unittest
from evaluation.objective17.trace import trace_other_study
from evaluation.objective17.test_trace import MemoryJournal

class FoundationTests(unittest.TestCase):
    def test_one_call_and_reason(self):
        j=MemoryJournal()
        calls=[]
        def infer(prompt,request,schema):
            calls.append(schema)
            self.assertIn("foundation",schema["required"])
            self.assertEqual(set(request),{"note","question"})
            return {"value":{"status":"none_reported"},"evidence":["Nunca participó"],
                    "foundation":"explicit_negation"}
        trace_other_study("Nunca participó",j,with_foundation=True,infer=infer)
        self.assertEqual(len(calls),1)
        self.assertEqual(j.events[1][0]["foundation"],"explicit_negation")

    def test_unknown_has_reason(self):
        j=MemoryJournal()
        trace_other_study("Nota",j,with_foundation=True,
            infer=lambda *a:{"value":None,"evidence":[],"foundation":"uncertain"})
        self.assertEqual(j.events[1][0]["foundation"],"uncertain")
        self.assertEqual(j.events[1][1],"missing")

    def test_free_text_not_persisted(self):
        j=MemoryJournal()
        trace_other_study("Nota",j,with_foundation=True,
            infer=lambda *a:{"value":None,"evidence":[],"foundation":"texto libre"})
        self.assertEqual(j.events[1][1],"invalid_schema")
        self.assertNotIn("texto libre",str(j.events))

    def test_example_only_changes_prompt(self):
        from evaluation.objective18.example_prompt import infer_example, SYSTEM
        j=MemoryJournal()
        calls=[]
        note="Nunca participó"
        def infer(prompt,request,schema):
            calls.append((prompt,request,schema))
            return {"value":{"status":"none_reported"},"evidence":[note],
                    "foundation":"explicit_negation"}
        trace_other_study(note,j,with_foundation=True,
            infer=lambda *args:infer_example(*args,infer=infer))
        self.assertEqual(len(calls),1)
        prompt,request,schema=calls[0]
        self.assertEqual(prompt,SYSTEM)
        self.assertEqual(request,{"note":note})
        self.assertIn("foundation",schema["required"])
        self.assertIn("Check completado:",prompt)
        self.assertEqual(j.events[1][0]["foundation"],"explicit_negation")

    def test_example_quote_not_accepted_as_patient_evidence(self):
        from evaluation.objective18.example_prompt import infer_example
        j=MemoryJournal()
        trace_other_study("Nota sin dato",j,with_foundation=True,
            infer=lambda *args:infer_example(*args,infer=lambda *a:{
                "value":{"status":"none_reported"},
                "evidence":["No registra participación en otros estudios."],
                "foundation":"explicit_negation"}))
        self.assertEqual(j.events[1][1],"invalid_literal")
