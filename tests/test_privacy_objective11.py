"""Known named regressions under positive projection (legacy suite in bdb6e93)."""
import unittest
from uc_christus.privacy import sanitize

class PrivacyObjective11Tests(unittest.TestCase):
    def test_homonyms_and_lowercase_names(self):
        for raw in ("La paciente es rosa blanca.","laura tiene 55 años.",
                    "Paciente abril mayo de 55 años.","Paciente rojas de 55 años.",
                    "paciente pérez de 55 años.","La paciente es contreras.",
                    "Edad 55 años. Hablé con fuentes.","Edad 55 años. El médico es Soto.",
                    "Edad 55 años. GONZALEZ refiere buen estado.","Edad 55 años. Es atendido por pérez.",
                    "Edad 55 años. Datos de contacto: Juan Usa Insulina, correo p@example.test.",
                    "Edad 55 años. Datos de contacto: Insulina Suspendida, correo p@example.test."):
            self.assertTrue(sanitize(raw).text in (" ","Edad 55 años."),"identity retained")
    def test_new_language_and_literal_evidence(self):
        raw="Edad 55 años. Describe vértigo y refiere hormigueo intermitente."
        safe=sanitize(raw)
        self.assertEqual(safe.text,"Edad 55 años.")
        self.assertEqual(safe.evidence(0,len(safe.text)),"Edad 55 años.")

if __name__=="__main__":
    unittest.main()
