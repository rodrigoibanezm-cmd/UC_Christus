"""Development regressions discovered after the frozen cohort; not independent."""
import unittest
from unittest.mock import patch
from uc_christus.privacy import PrivacyBlocked, sanitize


class PrivacyObjective11Tests(unittest.TestCase):
    def test_homonyms_and_lowercase_names(self):
        for raw in ("La paciente es rosa blanca.", "laura tiene 55 años.",
                    "Paciente abril mayo de 55 años.",
                    "Edad 55 años. Datos de contacto: Juan Usa Insulina, correo p@example.test.",
                    "Edad 55 años. Datos de contacto: Insulina Suspendida, correo p@example.test."):
            with self.assertRaises(PrivacyBlocked):
                sanitize(raw)

    def test_detector_unavailable_fails_closed(self):
        for detector in ("_model", "_given_names"):
            with patch("uc_christus.privacy."+detector, side_effect=PrivacyBlocked("local_detector_unavailable")):
                with self.assertRaises(PrivacyBlocked):
                    sanitize("Edad 55 años.")
        with patch("uc_christus.privacy._surnames", side_effect=PrivacyBlocked("local_detector_unavailable")):
            with self.assertRaises(PrivacyBlocked):
                sanitize("Edad 55 años. Datos de contacto: Clara Pérez, correo p@example.test.")

    def test_new_language_and_literal_evidence(self):
        raw = "Edad 55 años. Describe vértigo y refiere hormigueo intermitente."
        safe = sanitize(raw)
        self.assertEqual(safe.text, raw)
        self.assertEqual(safe.evidence(0, len(raw)), raw)


if __name__=="__main__":
    unittest.main()
