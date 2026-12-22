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
