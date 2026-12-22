"""Trusted local ingress; no external model call. PostgreSQL P3 is mandatory."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import hashlib
import hmac
import os
from pathlib import Path
import re
import stat
from time import monotonic
from uuid import UUID, uuid5

from .privacy import PrivacyBlocked, SafeNote, VERSION, sanitize
from .local_evidence import LocalEvidenceStore
from .fixture_privacy import sanitize_version, VERSION as FIXTURE_VERSION


class IngressUnavailable(Exception):
    """Fixed message, no database error details or raw input."""


@dataclass(frozen=True)
class Context:
    tenant_id: UUID
    actor_id: UUID
    request_id: UUID
    source_role: str = "integration"

    def __post_init__(self):
        if not all(isinstance(x, UUID) for x in (self.tenant_id, self.actor_id, self.request_id)):
            raise ValueError("invalid_context")
        if self.source_role not in ("integration", "worker"):
            raise ValueError("invalid_context")


@dataclass(frozen=True)
class NoteInput:
    note_code: str = field(repr=False)
    patient_code: str = field(repr=False)
    physician_id: UUID = field(repr=False)
    identifier_type: str = field(repr=False)
    sex_code: str = field(repr=False)
    raw: str = field(repr=False)
    revision: int = 1

    def validate(self):
        # Scope: challenge pseudonyms, not arbitrary source identifiers.
        if not (
            isinstance(self.note_code, str) and re.fullmatch(r"NOTA-[0-9]{3}", self.note_code)
            and isinstance(self.patient_code, str) and re.fullmatch(r"PAC-[0-9]{3}", self.patient_code)
            and isinstance(self.physician_id, UUID)
            and self.identifier_type in ("1", "2", "4", "5", "6", "7", "8")
            and self.sex_code in ("1", "2", "3", "93", "99")
            and type(self.revision) is int and 0 < self.revision <= 2147483647
        ):
            raise PrivacyBlocked("invalid_metadata")


@dataclass(frozen=True)
class Admission:
    run_id: UUID
    note_id: UUID | None
    status: str
    safe: SafeNote | None = field(default=None, repr=False)

    def projection_payload(self):
        if self.status != "privacidad_validada" or self.safe is None:
            raise PrivacyBlocked("not_admitted")
        return self.safe.projection_payload()


def _context(conn, ctx):
    conn.execute("SELECT set_config('uc.tenant_id', %s, true), set_config('uc.actor_id', %s, true)",
                 (str(ctx.tenant_id), str(ctx.actor_id)))


def _event(conn, ctx, run_id, kind, reason, duration, privacy_version=VERSION):
    conn.execute(
        """INSERT INTO uc.execution_journal
        (tenant_id,run_id,idempotency_key,actor_id,stage,event_type,reason_code,versions,duration_ms)
        VALUES (%s,%s,%s,%s,'privacy',%s,%s,jsonb_build_object('privacy',%s::text),%s)""",
        (ctx.tenant_id, run_id, uuid5(ctx.request_id, kind), ctx.actor_id, kind, reason, privacy_version, duration),
    )


def _fallback(path: Path, ctx: Context, run_id: UUID | None, *,
              event="privacy_persistence_failed", version=VERSION):
    """Restricted local P3 incident record when remote persistence is uncertain.
    No raw data, source identifiers, error details or automatic replay.
    """
    record = json.dumps({
        "tenant_id": str(ctx.tenant_id), "actor_id": str(ctx.actor_id),
        "request_id": str(ctx.request_id), "run_id": str(run_id) if run_id else None,
        "event": event, "version": version,
        "at": datetime.now(timezone.utc).isoformat(),
    }, separators=(",", ":")).encode() + b"\n"
    # Linux local origin; configured private directory, not a shared log sink.
    fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise OSError("unsafe_fallback")
        if os.write(fd, record) != len(record):
            raise OSError("short_fallback_write")
        os.fsync(fd)
    finally:
        os.close(fd)


def _terminal(conn, ctx, run_id):
    return conn.execute(
        """SELECT 1 FROM uc.execution_journal WHERE tenant_id=%s AND run_id=%s
        AND stage='privacy' AND event_type IN ('privacidad_validada','bloqueado_privacidad','error_privacidad')""",
        (ctx.tenant_id, run_id),
    ).fetchone()


def _lock_run(conn, ctx, run_id):
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s::text || %s::text,0))",
                 (ctx.tenant_id, run_id))


def _raw_anchor(ctx,run_id,raw):
    """Key from separate operator configuration; only HMAC enters DB."""
    try:
        key=bytes.fromhex(os.environ["UC_RAW_ANCHOR_KEY"])
        if len(key)!=32:
            raise ValueError()
        message=(str(ctx.tenant_id)+":"+str(run_id)+":"+raw).encode("utf-8")
        return hmac.new(key,message,hashlib.sha256).hexdigest()
    except (KeyError,ValueError,TypeError):
        raise PrivacyBlocked("anchor_key_unavailable") from None


def admit(conn, ctx: Context, note: NoteInput, fallback_path: Path,
          *, evidence_store: LocalEvidenceStore, privacy_version=VERSION) -> Admission:
    """Connection must be idle and use a trusted non-owner runtime login.

    Commit ingress before processing. A terminal request is never dispatched
    twice; an explicit new request is required for reprocessing. No raw note
    or local offset map enters SQL, errors, logs or the external DTO.
    """
    # Objective 13 candidate: positive projection is not approved for
    # remote persistence. Only disposable local synthetic PG is permitted.
    if privacy_version not in (VERSION,FIXTURE_VERSION):
        raise IngressUnavailable("unknown_privacy_version")
    if conn.info.dbname != 'uc_test' or conn.info.host not in ('localhost','127.0.0.1','::1','/var/run/postgresql',''):
        raise IngressUnavailable('objective13_local_test_only')
    run_id = None
    started = monotonic()
    try:
        # psycopg transaction() nests if already in a transaction. Refuse that
        # case: returning before the outer commit would violate the gate.
        if conn.info.transaction_status.name != "IDLE":
            raise IngressUnavailable("connection_not_idle")
        with conn.transaction():
            _context(conn, ctx)
            run_id = conn.execute("SELECT uc.start_run(%s,%s,%s)",
                                  (ctx.tenant_id, ctx.request_id, ctx.source_role)).fetchone()[0]
        with conn.transaction():
            _context(conn, ctx)
            _lock_run(conn, ctx, run_id)
            if _terminal(conn, ctx, run_id):
                return Admission(run_id, None, "solicitud_ya_procesada")
            try:
                note.validate()
                safe = sanitize(note.raw) if privacy_version==VERSION else sanitize_version(note.raw,privacy_version)
                safe.projection_payload()
            except PrivacyBlocked as exc:
                _event(conn, ctx, run_id, "bloqueado_privacidad", exc.reason, int((monotonic()-started)*1000), privacy_version)
                return Admission(run_id, None, "bloqueado_privacidad")
            except Exception:
                _event(conn, ctx, run_id, "error_privacidad", "local_processing_error", int((monotonic()-started)*1000))
                return Admission(run_id, None, "error_privacidad")
            note_id = conn.execute(
                """INSERT INTO uc.clinical_notes
                (tenant_id,run_id,source_note_code,revision,patient_code,physician_actor_id,
                 identifier_type,biological_sex_code,redacted_text,privacy_version,raw_anchor)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING note_id""",
                (ctx.tenant_id, run_id, note.note_code, note.revision, note.patient_code,
                 note.physician_id, note.identifier_type, note.sex_code, safe.text, privacy_version, _raw_anchor(ctx,run_id,note.raw)),
            ).fetchone()[0]
            # The local manifest must be durable before the DB can confirm privacy.
            # An orphan after rollback is not usable: recovery requires committed P3.
            if privacy_version==VERSION:
                evidence_store.save(ctx.tenant_id, run_id, note_id, note.raw, safe)
            else:
                evidence_store.save(ctx.tenant_id, run_id, note_id, note.raw, safe, privacy_version=privacy_version)
            _event(conn, ctx, run_id, "privacidad_validada", None, int((monotonic()-started)*1000), privacy_version)
        return Admission(run_id, note_id, "privacidad_validada", safe)
    except Exception:
        # Database/commit failure: no dispatch. If ingress is confirmed and
        # the DB is reachable, record a terminal technical event in a new
        # transaction. An ambiguous commit may already have a terminal event.
        if run_id is not None:
            try:
                if conn.info.transaction_status.name == "IDLE":
                    with conn.transaction():
                        _context(conn, ctx)
                        _lock_run(conn, ctx, run_id)
                        if not _terminal(conn, ctx, run_id):
                            _event(conn, ctx, run_id, "error_privacidad", "persistence_failed",
                                   int((monotonic()-started)*1000))
            except Exception:
                pass  # local incident is mandatory below
        # Never expose driver exceptions (which can contain SQL values).
        try:
            _fallback(fallback_path, ctx, run_id)
        except Exception:
            raise IngressUnavailable("privacy_persistence_and_local_journal_failed") from None
        raise IngressUnavailable("privacy_persistence_failed") from None


def recover_evidence(conn, ctx: Context, run_id: UUID, raw: str,
                     evidence_store: LocalEvidenceStore) -> SafeNote:
    """Local verification only; not a second admission or external dispatch.

    The authenticated original integration actor must supply the original
    request and exact RAW. Never recover from a manifest alone.
    """
    if not isinstance(run_id, UUID) or conn.info.transaction_status.name != "IDLE":
        raise PrivacyBlocked("evidence_recovery_denied")
    try:
        with conn.transaction():
            _context(conn, ctx)
            row = conn.execute(
                """SELECT n.note_id,n.redacted_text,n.privacy_version,n.raw_anchor
                FROM uc.clinical_notes n
                JOIN uc.execution_runs r ON (r.tenant_id,r.run_id)=(n.tenant_id,n.run_id)
                WHERE n.tenant_id=%s AND n.run_id=%s AND r.source_actor_id=%s
                AND r.idempotency_key=%s AND r.source_role=%s
                AND EXISTS (SELECT 1 FROM uc.execution_journal j
                    WHERE j.tenant_id=n.tenant_id AND j.run_id=n.run_id
                    AND j.stage='privacy' AND j.event_type='privacidad_validada')""",
                (ctx.tenant_id, run_id, ctx.actor_id, ctx.request_id, ctx.source_role),
            ).fetchone()
            if row is None or row[2] not in (VERSION,FIXTURE_VERSION) or not row[3] or not hmac.compare_digest(row[3],_raw_anchor(ctx,run_id,raw)):
                raise PrivacyBlocked("evidence_recovery_denied")
            if row[2]==VERSION:
                return evidence_store.verify(ctx.tenant_id, run_id, row[0], raw, row[1])
            return evidence_store.verify(ctx.tenant_id, run_id, row[0], raw, row[1], privacy_version=row[2])
    except PrivacyBlocked:
        raise
    except Exception:
        raise PrivacyBlocked("evidence_recovery_failed") from None
