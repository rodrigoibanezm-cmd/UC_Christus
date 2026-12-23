import hashlib,json
from pathlib import Path
from evaluation.objective35.component import KEYS

HERE=Path(__file__).parent
def frozen(name,sha):
    raw=(HERE/name).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=sha:raise ValueError("cohort_modified")
    return json.loads(raw)
def borders():
    rows=frozen("borders.json","43e170b65a2d1d151c40a16395f13588a894cb493b17b6fee155a59c52a6ad4a")
    if len(rows)!=30 or len({r["id"] for r in rows})!=30 or len({r["texto_clinico"] for r in rows})!=30 or any(set(r)!={"id","texto_clinico"} or not 1<=len(r["texto_clinico"])<=600 for r in rows):
        raise ValueError("invalid_borders")
    return rows
def labels():
    rows=frozen("border_labels.json","8f80ae680946d9b0f5311f0487c862a3ae2a266d6779067446fe8331fc23a088")
    notes={r["id"]:r["texto_clinico"] for r in borders()}
    if len(rows)!=30 or {r["id"] for r in rows}!=set(notes):raise ValueError("invalid_labels")
    for r in rows:
        if set(r["facts"])!=set(KEYS):raise ValueError("invalid_facts")
        for f in r["facts"].values():
            if any(q not in notes[r["id"]] for q in f["evidence"]):raise ValueError("invalid_reference")
    return {r["id"]:r for r in rows}
