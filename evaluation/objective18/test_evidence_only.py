import unittest
from evaluation.objective18.evidence_only import trace_evidence, matches_reference
from evaluation.objective17.test_trace import MemoryJournal

class EvidenceTests(unittest.TestCase):
    def test_p3_accepts_evidence_reason(self):
        from evaluation.objective17.trace import REASONS
        self.assertIn("evidence_only", REASONS)

    def test_literal_only(self):
        j=MemoryJournal()
        def infer(prompt, request, schema):
            self.assertEqual(j.events, ["begin"])
            self.assertEqual(schema["required"], ["evidence"])
            return {"evidence":["Nunca participó"]}
        trace_evidence("Nunca participó",j,infer=infer)
        data,reason,_=j.events[1]
        self.assertEqual(reason,"evidence_only")
        self.assertEqual(data["validation"],"evidence_only")
        self.assertIsNone(data["value"])
        self.assertEqual(data["evidence_refs"],[[0,15]])
        self.assertNotIn("Nunca participó",str(data))

    def test_missing_invalid_and_privacy(self):
        for answer,reason in [({"evidence":[]},"missing"),
            ({"evidence":["inventada"]},"invalid_literal"),
            ({"evidence":["Nombre ficticio"]},"privacy_withheld"),
            ({"evidence":[],"value":None},"invalid_schema")]:
            j=MemoryJournal()
            trace_evidence("Nombre ficticio",j,annotated_secrets=("Nombre ficticio",),infer=lambda *a:answer)
            self.assertEqual(j.events[1][1],reason)
            self.assertEqual(j.events[1][0]["evidence_refs"],[])

    def test_minimal_reference(self):
        from evaluation.objective18.scoring import minimal_match
        note = "No usa insulina. Nunca participó; su hermano sí"
        start = note.index("Nunca participó")
        end = start + len("Nunca participó")
        self.assertTrue(minimal_match(note,[(start,end)],"Nunca participó"))
        self.assertFalse(minimal_match(note,[(0,15),(start,end)],"Nunca participó"))
        self.assertFalse(minimal_match(note,[(start,len(note))],"Nunca participó"))
        self.assertFalse(minimal_match(note,[(start,end-1)],"Nunca participó"))
        self.assertTrue(minimal_match("Nunca participó.",[(0,16)],"Nunca participó"))
        self.assertTrue(minimal_match(note,[],None))
        self.assertFalse(minimal_match(note,[(start,end)],None))

    def test_reference(self):
        self.assertTrue(matches_reference("Nunca participó",[(0,15)],"Nunca participó"))
        self.assertFalse(matches_reference("Nunca participó",[(6,15)],"Nunca participó"))
        self.assertTrue(matches_reference("Nota",[],None))
