"""Trusted origin orchestration. P1 facts and P3 commit together."""
from dataclasses import dataclass
import hashlib
import re
from time import monotonic
from uuid import UUID, uuid4

from psycopg.types.json import Jsonb

from .ingress import Context, _context, _fallback, _lock_run, recover_evidence
from .privacy import VERSION as PRIVACY_VERSION
from .p1 import VERSION, PROMPT_VERSION, P1Error, extract
from .fixture_privacy import FixtureNote, VERSION as FIXTURE_VERSION
from .projection import Fact, FIELDS
from .p2 import CertifiedFact, validate_facts


@dataclass(frozen=True)
class P1Result:
    run_id: UUID
    evaluation_id: UUID
    status: str


def _event(conn, ctx, rid, eid, kind, versions, reason=None, duration=None, cost=None):
    conn.execute("""INSERT INTO uc.execution_journal
        (tenant_id,run_id,evaluation_id,idempotency_key,actor_id,stage,event_type,
         versions,reason_code,duration_ms,cost_usd)
        VALUES (%s,%s,%s,%s,%s,'p1',%s,%s,%s,%s,%s)""",
        (ctx.tenant_id,rid,eid,uuid4(),ctx.actor_id,kind,Jsonb(versions),reason,duration,cost))


def certify(conn, ctx: Context, origin_run: UUID, raw: str, study_id: UUID,
            evidence_store, fallback_path, *, selector=None,
            previous_run: UUID | None = None, reevaluation_key: UUID | None = None,
            fixture_interpreter=None):
    """Same authenticated origin actor; explicit new key and prior evaluation
    for reevaluation. No P2, no clinical result, no implicit model calls."""
    rid, eid = origin_run, None
    owned = False
    attempted = False
    started = monotonic()
    versions = {"p1": VERSION, "privacy": PRIVACY_VERSION, "prompt": PROMPT_VERSION,
                "model": "none"}
    try:
        if (conn.info.transaction_status.name != "IDLE"
                or not all(isinstance(x, UUID) for x in (origin_run, study_id))
                or (previous_run is None) != (reevaluation_key is None)
                or (previous_run is not None and not all(isinstance(x, UUID) for x in
                                                       (previous_run, reevaluation_key)))):
            raise P1Error("invalid_p1_context")
        if selector is not None and fixture_interpreter is not None:
            raise P1Error("ambiguous_interpreter")
        if selector is not None:
            from .selector import ChatSelector
            if isinstance(selector, ChatSelector):
                raise P1Error('external_selector_pending_privacy_audit')
            if not isinstance(selector.model, str) or not re.fullmatch(r"[A-Za-z0-9._:/-]{1,100}", selector.model):
                raise P1Error("invalid_selector")
            versions["model"] = selector.model
        # Recover from committed privacy + local RAW manifest, never caller DTO.
        safe = recover_evidence(conn, ctx, origin_run, raw, evidence_store)
        fixture_mode = type(safe) is FixtureNote
        if fixture_mode:
            if conn.info.dbname!="uc_test" or conn.info.host not in ("localhost","127.0.0.1","::1","/var/run/postgresql",""):
                raise P1Error("fixture_local_database_only")
            if fixture_interpreter is None or fixture_interpreter.model != "gemini-3.8-flash":
                raise P1Error("fixture_interpreter_required")
            prompt_version = getattr(fixture_interpreter, "prompt_version", "gemini-json-v1")
            if prompt_version not in ("gemini-json-v1", "gemini-integrated-v2", "gemini-consolidated-v3"):
                raise P1Error("invalid_fixture_prompt_version")
            versions.update(p1="p1-gemini-fixture-v1",privacy=FIXTURE_VERSION,
                            prompt=prompt_version,model=fixture_interpreter.model)
            if prompt_version=="gemini-consolidated-v3":
                mode=getattr(fixture_interpreter,"inference_mode",None)
                if mode not in ("replay","live"):raise P1Error("invalid_inference_mode")
                versions["inference_mode"]=mode
        elif fixture_interpreter is not None:
            raise P1Error("fixture_interpreter_not_authorized")
        with conn.transaction():
            _context(conn, ctx)
            note_id, sex = conn.execute("""SELECT note_id,biological_sex_code FROM uc.clinical_notes
                WHERE tenant_id=%s AND run_id=%s""", (ctx.tenant_id, origin_run)).fetchone()
            if previous_run is not None:
                prior = conn.execute("""SELECT 1 FROM uc.evaluations WHERE tenant_id=%s
                    AND run_id=%s AND note_id=%s AND pipeline_status<>'p1_en_curso'""",
                    (ctx.tenant_id,previous_run,note_id)).fetchone()
                if not prior:
                    raise P1Error("invalid_reevaluation_lineage")
                rid = conn.execute("SELECT uc.start_run(%s,%s,%s,%s)",
                    (ctx.tenant_id,reevaluation_key,ctx.source_role,previous_run)).fetchone()[0]
            _lock_run(conn, ctx, rid)
            existing = conn.execute("""SELECT evaluation_id,pipeline_status,note_id,study_version_id,engine_versions
                FROM uc.evaluations WHERE tenant_id=%s AND run_id=%s""",
                (ctx.tenant_id,rid)).fetchone()
            if existing:
                if existing[2:4] != (note_id, study_id) or existing[4].get("privacy")!=versions["privacy"] or existing[4].get("p1")!=versions["p1"] or existing[4].get("prompt")!=versions["prompt"] or existing[4].get("model")!=versions["model"] or existing[4].get("inference_mode")!=versions.get("inference_mode"):
                    raise P1Error("evaluation_request_conflict")
                return P1Result(rid,existing[0],existing[1])
            eid = conn.execute("""INSERT INTO uc.evaluations
                (tenant_id,run_id,note_id,study_version_id,engine_versions,input_fingerprint)
                VALUES (%s,%s,%s,%s,%s,%s) RETURNING evaluation_id""",
                (ctx.tenant_id,rid,note_id,study_id,Jsonb(versions),
                 hashlib.sha256(safe.text.encode()).hexdigest())).fetchone()[0]
        owned = True
        model_calls = 0
        cost = 0
        if fixture_mode:
            with conn.transaction():
                _context(conn,ctx)
                _lock_run(conn,ctx,rid)
                _event(conn,ctx,rid,eid,"p1_model_started",versions)
            attempted = True
            facts,usage = fixture_interpreter.interpret(safe.text)
            model_calls = 1
            if versions.get("prompt")=="gemini-consolidated-v3":
                model_calls=fixture_interpreter.model_calls
                replayed=fixture_interpreter.replayed_proposals
                fallback_calls=fixture_interpreter.fallback_attempts
                if (any(type(n) is not int for n in (model_calls,replayed,fallback_calls))
                    or fallback_calls not in (0,1)
                    or (model_calls,replayed)!=( (0,1+fallback_calls) if versions["inference_mode"]=="replay" else (1+fallback_calls,0))):
                    raise P1Error("invalid_inference_accounting")
                versions.update(replayed_proposals=replayed,fallback_attempts=fallback_calls)
            cost = usage["estimated_usd"] if usage is not None else None
            if (type(facts) is not tuple or tuple(f.field_code for f in facts)!=FIELDS
                or any(type(f) is not Fact or f.source!="llm_extraction"
                    or f.state not in ("accepted","missing","conflicting")
                    or (f.state in ("accepted","conflicting") and not f.evidence) for f in facts)):
                raise P1Error("invalid_fixture_facts")
            validate_facts(tuple(CertifiedFact(f.field_code,f.state,f.value,f.unit) for f in facts))
            facts=list(facts)
            if facts[1].state=="accepted" and sex in ("1","2") and facts[1].value!=sex:
                facts[1]=Fact("sex","conflicting",evidence=facts[1].evidence,source="llm_extraction",audit={"reason":"metadata_conflict"})
        else:
            facts = list(extract(safe, sex))
        with conn.transaction():
            _context(conn, ctx)
            _lock_run(conn, ctx, rid)
            evidence_ids = {}
            for fact in facts:
                fid = conn.execute("""INSERT INTO uc.clinical_facts
                    (tenant_id,evaluation_id,field_code,state,normalized_value,unit,source,choice_audit)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s) RETURNING fact_id""",
                    (ctx.tenant_id,eid,fact.field_code,fact.state,
                     Jsonb(fact.value) if fact.state=="accepted" else None,
                     fact.unit,fact.source,Jsonb(fact.audit))).fetchone()[0]
                for ev in fact.evidence:
                    if ev not in evidence_ids:
                        if safe.evidence(ev.start,ev.end) != ev.text:
                            raise P1Error("evidence_mismatch")
                        evidence_ids[ev] = conn.execute("""INSERT INTO uc.evidence_fragments
                            (tenant_id,evaluation_id,start_offset,end_offset,literal_text,origin_verified)
                            VALUES (%s,%s,%s,%s,%s,true) RETURNING evidence_id""",
                            (ctx.tenant_id,eid,ev.start,ev.end,ev.text)).fetchone()[0]
                    conn.execute("INSERT INTO uc.fact_evidence VALUES (%s,%s,%s,%s)",
                                 (ctx.tenant_id,eid,fid,evidence_ids[ev]))
            conn.execute("UPDATE uc.evaluations SET pipeline_status='p1_validado' WHERE tenant_id=%s AND evaluation_id=%s",
                         (ctx.tenant_id,eid))
            _event(conn,ctx,rid,eid,"p1_completed",{**versions,"model_calls":model_calls},
                   duration=int((monotonic()-started)*1000),cost=cost)
        return P1Result(rid,eid,"p1_validado")
    except Exception:
        # No partial facts, no clinical result. Do not overwrite a concurrent
        # or already committed successful evaluation on ambiguous commit.
        try:
            if conn.info.transaction_status.name == "IDLE":
                with conn.transaction():
                    _context(conn, ctx)
                    if owned:
                        changed = conn.execute("""UPDATE uc.evaluations SET pipeline_status='error_tecnico'
                            WHERE tenant_id=%s AND evaluation_id=%s AND pipeline_status='p1_en_curso'
                            RETURNING evaluation_id""", (ctx.tenant_id,eid)).fetchone()
                        if changed:
                            _event(conn,ctx,rid,eid,"p1_failed",versions,"p1_execution_failed",
                                   cost=((getattr(fixture_interpreter,"last_usage",None) or {}).get("estimated_usd") if attempted else None))
                    else:
                        # Only log on an origin belonging to this authenticated request.
                        if conn.execute("""SELECT 1 FROM uc.execution_runs WHERE tenant_id=%s AND run_id=%s
                            AND source_actor_id=%s AND idempotency_key=%s""",
                            (ctx.tenant_id,origin_run,ctx.actor_id,ctx.request_id)).fetchone():
                            _event(conn,ctx,origin_run,None,"p1_rejected",versions,"p1_admission_failed")
        except Exception:
            pass
        try:
            _fallback(fallback_path,ctx,rid,event="p1_execution_failed",version=VERSION)
        except Exception:
            raise P1Error("p1_and_local_journal_failed") from None
        raise P1Error("p1_execution_failed") from None
