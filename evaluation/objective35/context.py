"""Bounded review context around certified anchors, not new semantic evidence."""
import re
from .cohort import borders
from .component import KEYS

MAX_CONTEXT = 200
# Semicolons may link competing records and qualifiers; retain them.
BREAK = re.compile(r"[.!?](?=\s|$)|[\r\n]+")

def contextualize(note, facts):
    if type(note) is not str or note not in {r["texto_clinico"] for r in borders()}:
        raise ValueError("unapproved_context_note")
    result={}
    separators=list(BREAK.finditer(note))
    for key in KEYS:
        f=facts[key]
        state,value=f["state"],f["value"]
        contexts=[]
        anchors=f["ranges"] if state in ("accepted","conflicting") else []
        valid=state in ("accepted","conflicting","missing") and (
            state=="missing" or bool(anchors))
        for a,b in anchors:
            if type(a) is not int or type(b) is not int or not 0<=a<b<=len(note):
                valid=False;continue
            left=max((m.end() for m in separators if m.end()<=a),default=0)
            right=min((m.end() for m in separators if m.end()>=b),default=len(note))
            while left<a and note[left].isspace():left+=1
            if not left<=a<b<=right or right-left>MAX_CONTEXT:
                valid=False;continue
            span=[left,right]
            if span not in contexts:contexts.append(span)
        result[key]=dict(state=state,value=value,anchor_ranges=anchors,ranges=contexts,
                         context_valid=valid,source="backend_literal_context")
    return result
