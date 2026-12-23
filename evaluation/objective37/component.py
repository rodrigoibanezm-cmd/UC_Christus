"""Offline composition of temporal fallback with existing P1/P2 decisions.

No external provider is installed. A caller supplies a verified proposal reader.
No operational persistence, notice, or protocol changes.
"""
from evaluation.objective25.run import ControlledFailure
from evaluation.objective34.interpreter import certify_fields
from evaluation.objective36.component import certify as certify_answer
from uc_christus.fixture_privacy import approved_objective29,digest
from uc_christus.p2 import CertifiedFact,Decision,Outcome,evaluate,load_protocol
from uc_christus.temporal import TOKEN,normalize

def candidate_anchor(note,item,diagnostic,protocol):
    """Only a form rejection of one explicitly dated, literal observation.

    Existing calendar token recognition is a safety guard, not a new language
    parser or a source of the decision. No vocabulary/extensions are added.
    """
    if (diagnostic.get("state"),diagnostic.get("reason"))!=("rejected","expression_not_complete_or_ambiguous"):
        return None
    if type(item) is not dict or item.get("state")!="observed" or item.get("status") not in ("ended","dated"):
        return None
    expr=item.get("expression");quotes=item.get("evidence")
    if type(expr) is not str or not 1<=len(expr)<=100 or type(quotes) is not list or len(quotes)!=1:
        return None
    q=quotes[0]
    if type(q) is not str or not 1<=len(q)<=600 or note.count(q)!=1 or q.count(expr)!=1 or q==expr:
        return None
    a=note.index(q);b=a+len(q);start=a+q.index(expr);end=start+len(expr)
    tokens=[m for m in TOKEN.finditer(note) if a<=m.start() and m.end()<=b]
    if len(tokens)!=1 or not start<=tokens[0].start()<tokens[0].end()<=end:
        return None
    try:
        interval=normalize(tokens[0].group(),protocol.reference)
        if interval.start>protocol.reference or interval.end>protocol.reference:return None
    except (ValueError,OverflowError):
        return None
    return [start,end]

def resolve(note,proposal,answer_reader,protocol=None):
    """Replay P1 then P2, only consult answer_reader on an eligible rejection."""
    if type(note) is not str or digest(note) not in approved_objective29():
        raise ControlledFailure("external_payload_blocked")
    protocol=protocol or load_protocol()
    # The O36 question is tied to the frozen EST-01 protocol and window.
    if protocol!=load_protocol():raise ValueError("unsupported_protocol")
    facts,diag=certify_fields(note,proposal,protocol)
    baseline=evaluate(protocol,tuple(CertifiedFact(f.field_code,f.state,f.value,f.unit) for f in facts))
    primary=next(d for d in baseline.criteria if d.code=="otro_estudio")
    anchor=candidate_anchor(note,proposal["other_study"],diag["other_study"],protocol)
    audit=dict(primary_state=diag["other_study"]["state"],primary_reason=diag["other_study"]["reason"],
               primary_decision=primary.status,mechanism="primary",fallback_attempts=0)
    if primary.status!="sin_info" or anchor is None:
        return baseline,baseline,audit
    audit.update(mechanism="fallback_unresolved",anchor=anchor,fallback_attempts=1)
    try:
        response=answer_reader(note)
        r=certify_answer(note,response)
    except (ControlledFailure,ValueError,TypeError,KeyError,ArithmeticError):
        audit.update(reason="fallback_unavailable")
        return baseline,baseline,audit
    audit["fallback"]=r
    if not r["valid"] or r["decision"]=="sin_info":
        audit["reason"]="fallback_abstention_or_invalid"
        return baseline,baseline,audit
    if not any(a<=anchor[0]<anchor[1]<=b for a,b in r["ranges"]):
        audit["reason"]="fallback_evidence_not_linked"
        return baseline,baseline,audit
    audit.update(mechanism="fallback_literal_proposal",reason="literal_window_answer")
    replacement=Decision("otro_estudio",r["decision"],"semantic_window_answer",primary.fields)
    criteria=tuple(replacement if d.code=="otro_estudio" else d for d in baseline.criteria)
    # Only replace an unknown exclusion. All existing decisive exclusions/
    # inclusions are preserved by P2's baseline classification.
    if replacement.status=="cumple":result="no_candidato"
    elif baseline.result=="no_candidato":result=baseline.result
    elif any(d.status=="sin_info" for d in criteria):result="revisar"
    else:result="candidato"
    return baseline,Outcome(result,criteria),audit
