"""Explicit local P3 recovery. No automatic re-execution or deletion."""
from datetime import datetime
import json
import os
import re
import stat
from uuid import UUID,uuid5

from .access import require_role
from .ingress import _lock_run,_terminal,_event

EVENTS={"privacy_persistence_failed","p1_execution_failed","p2_execution_failed",
        "communication_failed","medical_action_failed"}
MAX_LOG=4_000_000


class RecoveryError(Exception):
    pass


def _records(path):
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as source:
        info=os.fstat(source.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid!=os.getuid()
                or info.st_mode&0o077 or info.st_size>MAX_LOG):
            raise RecoveryError("unsafe_incident_log")
        data=source.read(MAX_LOG+1)
    if len(data)>MAX_LOG:
        raise RecoveryError("oversized_incident_log")
    return data.splitlines()


def _parse(line):
    record=json.loads(line)
    if (type(record) is not dict or set(record)!={"tenant_id","actor_id","request_id","run_id","event","version","at"}
            or record["event"] not in EVENTS or not isinstance(record["version"],str)
            or not re.fullmatch(r"[a-z0-9.-]{1,64}",record["version"])):
        raise ValueError("invalid_incident")
    for k in ("tenant_id","actor_id","request_id"):
        UUID(record[k])
    if record["run_id"] is not None:
        UUID(record["run_id"])
    stamp=datetime.fromisoformat(record["at"])
    if stamp.tzinfo is None or len(record["at"])>40:
        raise ValueError("invalid_incident_time")
    return record


def reconcile(conn,ctx,path):
    """Import only incidents attributable to this authenticated actor.
    Stable key deduplicates repeat imports. Preserve local log and unresolved
    records; no claim of synchronization for unknown or unauthorized runs."""
    if conn.info.transaction_status.name!="IDLE":
        raise RecoveryError("connection_not_idle")
    counts={"imported":0,"already_imported":0,"unresolved":0}
    try:
        lines=_records(path)
        role=getattr(ctx,"role",getattr(ctx,"source_role",None))
        for line in lines:
            try:
                record=_parse(line)
            except (ValueError,TypeError,KeyError,AttributeError,RecursionError):
                counts["unresolved"]+=1
                continue
            if (record["tenant_id"]!=str(ctx.tenant_id) or record["actor_id"]!=str(ctx.actor_id)
                    or record["run_id"] is None):
                counts["unresolved"]+=1
                continue
            rid=UUID(record["run_id"])
            with conn.transaction():
                require_role(conn,ctx,role)
                _lock_run(conn,ctx,rid)
                if role in ("integration","worker"):
                    allowed=conn.execute("""SELECT 1 FROM uc.execution_runs WHERE tenant_id=%s AND run_id=%s
                        AND source_actor_id=%s AND source_role=%s AND idempotency_key=%s""",
                        (ctx.tenant_id,rid,ctx.actor_id,role,UUID(record["request_id"]))).fetchone()
                elif role=="physician" and record["event"]=="medical_action_failed":
                    allowed=conn.execute("""SELECT 1 FROM uc.medical_alerts a JOIN uc.evaluations e USING(tenant_id,evaluation_id)
                        WHERE a.tenant_id=%s AND e.run_id=%s AND a.physician_actor_id=%s""",
                        (ctx.tenant_id,rid,ctx.actor_id)).fetchone()
                else:
                    allowed=None
                if not allowed:
                    counts["unresolved"]+=1
                    continue
                key=uuid5(rid,json.dumps(record,sort_keys=True,separators=(",",":")))
                result=conn.execute("""INSERT INTO uc.execution_journal
                    (tenant_id,run_id,idempotency_key,actor_id,stage,event_type,reason_code,versions)
                    VALUES (%s,%s,%s,%s,'technical','local_incident_reconciled',%s,
                        jsonb_build_object('component_version',%s::text,'local_at',%s::text))
                    ON CONFLICT(tenant_id,run_id,idempotency_key) DO NOTHING RETURNING event_id""",
                    (ctx.tenant_id,rid,key,ctx.actor_id,record["event"],record["version"],record["at"])).fetchone()
                counts["imported" if result else "already_imported"]+=1
        return counts
    except Exception:
        raise RecoveryError("incident_reconciliation_failed") from None


def abandon_interrupted(conn,ctx,rid):
    """Operator-confirmed stopped worker only. Never silently restart a model.
    The original request owner may close an incomplete ingress or P1; a new
    request is required for reprocessing. Committed P2 results stay intact."""
    if not isinstance(rid,UUID) or conn.info.transaction_status.name!="IDLE":
        raise RecoveryError("invalid_recovery_context")
    try:
        with conn.transaction():
            require_role(conn,ctx,ctx.source_role)
            _lock_run(conn,ctx,rid)
            if not conn.execute("""SELECT 1 FROM uc.execution_runs WHERE tenant_id=%s AND run_id=%s
                AND source_actor_id=%s AND source_role=%s AND idempotency_key=%s""",
                (ctx.tenant_id,rid,ctx.actor_id,ctx.source_role,ctx.request_id)).fetchone():
                raise RecoveryError("recovery_denied")
            row=conn.execute("""SELECT evaluation_id,pipeline_status FROM uc.evaluations
                WHERE tenant_id=%s AND run_id=%s""",(ctx.tenant_id,rid)).fetchone()
            if row and row[1]=="p1_en_curso":
                conn.execute("""UPDATE uc.evaluations SET pipeline_status='error_tecnico'
                    WHERE tenant_id=%s AND evaluation_id=%s""",(ctx.tenant_id,row[0]))
                conn.execute("""INSERT INTO uc.execution_journal
                    (tenant_id,run_id,evaluation_id,idempotency_key,actor_id,stage,event_type,reason_code)
                    VALUES (%s,%s,%s,%s,%s,'technical','interrupted_p1_closed','operator_confirmed_stop')""",
                    (ctx.tenant_id,rid,row[0],uuid5(ctx.request_id,"interrupted_p1_closed"),ctx.actor_id))
                return "error_tecnico"
            if row is None and not _terminal(conn,ctx,rid):
                _event(conn,ctx,rid,"error_privacidad","operator_confirmed_stop",None)
                return "error_privacidad"
            return "no_change"
    except Exception:
        raise RecoveryError("recovery_denied") from None
