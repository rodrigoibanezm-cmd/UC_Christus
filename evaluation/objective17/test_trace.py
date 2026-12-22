import unittest
from .trace import trace_other_study, TraceError

class MemoryJournal:
    def __init__(self,fail=False):
        self.events=[]
        self.fail=fail
    def begin(self):
        self.events.append("begin")
        if self.fail:
            raise TraceError("p3_start_failed")
    def result(self,data,reason,seconds):
        self.events.append((data,reason,seconds))

class TraceTests(unittest.TestCase):
    def test_started_before_inference_and_no_raw(self):
        journal=MemoryJournal()
        def infer(*args):
            self.assertEqual(journal.events,["begin"])
            return {"value":{"status":"none_reported"},"evidence":["Nunca participó"]}
        trace_other_study("Nunca participó",journal,infer=infer)
        data,reason,_=journal.events[1]
        self.assertEqual(reason,"proposed")
        self.assertEqual(data["value"],{"status":"none_reported"})
        self.assertEqual(data["evidence_refs"],[[0,15]])
        self.assertNotIn("Nunca participó",str(data))
        self.assertEqual(data["foundation"],"not_requested")

    def test_privacy_rejected_and_no_raw(self):
        journal=MemoryJournal()
        result=trace_other_study("Identidad Ficticia no participa",journal,
            annotated_secrets=("Identidad Ficticia",),
            infer=lambda *args:{"value":{"status":"none_reported"},"evidence":["Ficticia no participa"]})
        data,reason,_=journal.events[1]
        self.assertEqual(reason,"privacy_withheld")
        self.assertIsNone(data["value"])
        self.assertEqual(data["evidence_refs"],[])
        self.assertIsNone(result.candidate.fact.value)

    def test_no_inference_if_journal_fails(self):
        with self.assertRaises(TraceError):
            trace_other_study("Nota",MemoryJournal(True),
                infer=lambda *args:self.fail("must not infer"))

    def test_missing_and_invalid(self):
        for item,expected in [({"value":None,"evidence":[]},"missing"),
                               ({"value":{"status":"current"},"evidence":["inventada"]},"invalid_literal")]:
            j=MemoryJournal()
            trace_other_study("Nota",j,infer=lambda *args:item)
            self.assertEqual(j.events[1][1],expected)
            self.assertIsNone(j.events[1][0]["value"])
