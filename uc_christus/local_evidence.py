"""Origin-only durable evidence manifests. Never deploy or expose via MCP.

The original remains in local RAW. A manifest contains no original text or
identity values; re-verification requires the exact original, not just a hash.
"""
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path
import stat
from uuid import UUID, uuid4

from .privacy import PrivacyBlocked, SafeNote, VERSION, sanitize
from .fixture_privacy import sanitize_version

MAX_MANIFEST = 2_000_000


def _digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _record(tenant_id, run_id, note_id, raw, safe, version=VERSION):
    return {
        "tenant_id": str(tenant_id), "run_id": str(run_id), "note_id": str(note_id),
        "version": version, "original_sha256": _digest(raw),
        "safe_sha256": _digest(safe.text),
        "projection_sha256": _digest(json.dumps(safe.projection_payload(),sort_keys=True,separators=(",",":"))),
        "ranges": [asdict(span) for span in safe.ranges],
    }


def _encoded(record):
    return json.dumps(record, sort_keys=True, separators=(",", ":")).encode("ascii")


class LocalEvidenceStore:
    """Trusted local POSIX directory, owned by the process, mode 0700.

    Use a persistent volume outside the repo and cloud deployment. No raw
    clinical text, filenames from source input, or automatic export.
    """
    def __init__(self, directory: Path):
        self.directory = Path(directory)

    def _open(self):
        fd = os.open(self.directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        info = os.fstat(fd)
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
            os.close(fd)
            raise PrivacyBlocked("unsafe_evidence_directory")
        return fd

    @staticmethod
    def _name(tenant_id, run_id):
        if not isinstance(tenant_id, UUID) or not isinstance(run_id, UUID):
            raise PrivacyBlocked("invalid_evidence_identity")
        return f"{tenant_id}_{run_id}.json"

    @staticmethod
    def _read(directory_fd, name):
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory_fd)
        with os.fdopen(fd, "rb") as source:
            info = os.fstat(source.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or stat.S_IMODE(info.st_mode) != 0o600 or info.st_size > MAX_MANIFEST):
                raise PrivacyBlocked("unsafe_evidence_manifest")
            data = source.read(MAX_MANIFEST + 1)
            if len(data) > MAX_MANIFEST:
                raise PrivacyBlocked("invalid_evidence_manifest")
            return data

    def save(self, tenant_id: UUID, run_id: UUID, note_id: UUID, raw: str, safe: SafeNote, *, privacy_version=VERSION):
        """Durable before DB commit. Never replace an existing manifest."""
        if not isinstance(note_id, UUID) or (sanitize(raw) if privacy_version==VERSION else sanitize_version(raw,privacy_version)) != safe:
            raise PrivacyBlocked("evidence_source_mismatch")
        name = self._name(tenant_id, run_id)
        data = _encoded(_record(tenant_id, run_id, note_id, raw, safe, privacy_version))
        if len(data) > MAX_MANIFEST:
            raise PrivacyBlocked("invalid_evidence_manifest")
        fd = self._open()
        temp = f".{uuid4()}.tmp"
        created = False
        try:
            out = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                          0o600, dir_fd=fd)
            created = True
            with os.fdopen(out, "wb") as target:
                target.write(data)
                target.flush()
                os.fsync(target.fileno())
            try:
                os.link(temp, name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
            except FileExistsError:
                pass  # the existing immutable record must match below
            if self._read(fd, name) != data:
                raise PrivacyBlocked("evidence_manifest_conflict")
            os.fsync(fd)
        finally:
            try:
                if created:
                    os.unlink(temp, dir_fd=fd)
                    os.fsync(fd)
            finally:
                os.close(fd)

    def verify(self, tenant_id: UUID, run_id: UUID, note_id: UUID, raw: str,
               persisted_text: str, *, privacy_version=VERSION) -> SafeNote:
        """Recompute from local RAW and compare every offset and both digests."""
        try:
            safe = sanitize(raw) if privacy_version==VERSION else sanitize_version(raw,privacy_version)
            if safe.text != persisted_text or not isinstance(note_id, UUID):
                raise PrivacyBlocked("evidence_source_mismatch")
            expected = _encoded(_record(tenant_id, run_id, note_id, raw, safe, privacy_version))
            name = self._name(tenant_id, run_id)
            fd = self._open()
            try:
                if self._read(fd, name) != expected:
                    raise PrivacyBlocked("evidence_manifest_mismatch")
            finally:
                os.close(fd)
            return safe
        except (OSError, ValueError, TypeError):
            raise PrivacyBlocked("evidence_manifest_unavailable") from None
