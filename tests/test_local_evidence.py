import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from uuid import uuid4

from uc_christus.local_evidence import LocalEvidenceStore
from uc_christus.privacy import PrivacyBlocked, sanitize


class LocalEvidenceTests(unittest.TestCase):
    def test_restart_and_tamper(self):
        raw = "Edad 55 años. RUT: 12345678-K. HbA1c 7,5 %."
        safe = sanitize(raw)
        tenant, run, note = uuid4(), uuid4(), uuid4()
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            LocalEvidenceStore(directory).save(tenant, run, note, raw, safe)
            manifest = next(directory.glob("*.json"))
            self.assertEqual(manifest.stat().st_mode & 0o777, 0o600)
            content = manifest.read_bytes()
            self.assertNotIn(b"12345678", content)
            self.assertNotIn(b"HbA1c", content)
            # A separate interpreter has no access to the original in-memory map.
            code = """
import sys
from pathlib import Path
from uuid import UUID
from uc_christus.local_evidence import LocalEvidenceStore
raw = 'Edad 55 años. RUT: 12345678-K. HbA1c 7,5 %.'
safe = LocalEvidenceStore(Path(sys.argv[1])).verify(
    UUID(sys.argv[2]), UUID(sys.argv[3]), UUID(sys.argv[4]), raw,
    'Edad 55 años. HbA1c 7,5 %.')
assert safe.evidence(14, len(safe.text)) == 'HbA1c 7,5 %.'
"""
            subprocess.run([sys.executable, "-c", code, str(directory),
                            str(tenant), str(run), str(note)], check=True)
            store = LocalEvidenceStore(directory)
            for args in (
                (uuid4(), run, note, raw, safe.text),
                (tenant, uuid4(), note, raw, safe.text),
                (tenant, run, uuid4(), raw, safe.text),
                (tenant, run, note, raw.replace("12345678", "87654321"), safe.text),
                (tenant, run, note, raw, safe.text + " "),
            ):
                with self.assertRaises(PrivacyBlocked):
                    store.verify(*args)
            changed = json.loads(content)
            changed["ranges"][0]["original_start"] += 1
            manifest.write_text(json.dumps(changed))
            with self.assertRaises(PrivacyBlocked):
                store.verify(tenant, run, note, raw, safe.text)
            manifest.write_bytes(content)
            manifest.chmod(0o644)
            with self.assertRaises(PrivacyBlocked):
                store.verify(tenant, run, note, raw, safe.text)
            manifest.chmod(0o600)
            manifest.unlink()
            manifest.symlink_to("/dev/null")
            with self.assertRaises(PrivacyBlocked):
                store.verify(tenant, run, note, raw, safe.text)

    def test_no_overwrite_and_private_directory(self):
        raw = "Edad 55 años."
        safe = sanitize(raw)
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            store = LocalEvidenceStore(directory)
            tenant, run, note = uuid4(), uuid4(), uuid4()
            store.save(tenant, run, note, raw, safe)
            store.save(tenant, run, note, raw, safe)
            with self.assertRaises(PrivacyBlocked):
                store.save(tenant, run, uuid4(), raw, safe)
            directory.chmod(0o755)
            with self.assertRaises(PrivacyBlocked):
                store.verify(tenant, run, note, raw, safe.text)
            directory.chmod(0o700)
