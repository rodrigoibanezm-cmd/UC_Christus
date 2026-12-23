"""Temporary, bounded JSON proposals for approved synthetic temporal fixtures only."""
import hashlib
import json
import os
from pathlib import Path
import tempfile

from uc_christus.temporal import FIELDS

TRACE_VERSION = "objective32-trace-v1"


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode()).hexdigest()


def bounded(proposal):
    """Retain exact allowed payload, including nonliteral quotes; deny arbitrary fields."""
    if type(proposal) is not dict or not set(proposal) <= set(FIELDS):
        return False
    for item in proposal.values():
        if type(item) is not dict or not set(item) <= {"state", "expression", "evidence"}:
            return False
        for key, value in item.items():
            if key == "evidence":
                if type(value) is not list or len(value) > 4 or any(
                        type(q) is not str or len(q) > 600 for q in value):
                    return False
            elif value is not None and (type(value) is not str or len(value) > 600):
                return False
    return True


def save_private(path, data):
    """Atomic, owner-only temporary artifact; no logs or checked-in payload."""
    path = Path(path)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                     prefix=".temporal-trace-", delete=False) as f:
        temporary = Path(f.name)
        try:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
