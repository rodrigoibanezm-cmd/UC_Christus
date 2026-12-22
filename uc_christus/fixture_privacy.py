"""Restricted synthetic fixture policy; not a free-text anonymizer."""
from dataclasses import dataclass, field
import hashlib
import json
from pathlib import Path

from .projection import LiteralRange, PrivacyBlocked, VERSION as LEGACY_VERSION, sanitize

VERSION = "privacy-approved-fixture-1"
MANIFEST = Path(__file__).with_name("approved_fixture_sha256.json")
MANIFEST_SHA = "4ad4ef7978a4b654776a77beb4a4ba299050026a4fbf846b646125015aaf300f"


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def approved():
    raw=MANIFEST.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=MANIFEST_SHA:
        raise PrivacyBlocked("fixture_approval_modified")
    out=json.loads(raw)
    if len(out)!=30 or len(set(out.values()))!=30:
        raise PrivacyBlocked("invalid_fixture_approval")
    return out


NEW_MANIFEST = Path(__file__).with_name("approved_objective29_sha256.json")
NEW_MANIFEST_SHA = "8be1f0c3204ad0d8a8f649eb1b157008425ba5110fc4d8339efe3f916e6bb722"


def approved_objective29():
    raw = NEW_MANIFEST.read_bytes()
    if hashlib.sha256(raw).hexdigest() != NEW_MANIFEST_SHA:
        raise PrivacyBlocked("fixture_approval_modified")
    hashes = json.loads(raw)
    if type(hashes) is not list or len(hashes) != 49 or len(set(hashes)) != 49:
        raise PrivacyBlocked("invalid_fixture_approval")
    return frozenset(hashes)


def is_approved_fingerprint(fingerprint):
    """Shared closed-corpus check for inference and authorized audit reads."""
    return type(fingerprint) is str and (fingerprint in approved().values() or fingerprint in approved_objective29())


def authorize_clean(text):
    if type(text) is not str or not is_approved_fingerprint(digest(text)):
        raise PrivacyBlocked("fixture_not_authorized")


@dataclass(frozen=True)
class FixtureNote:
    text: str = field(repr=False)
    ranges: tuple[LiteralRange,...] = field(repr=False)

    def projection_payload(self):
        authorize_clean(self.text)
        if self.ranges!=(LiteralRange(0,len(self.text),0,len(self.text)),):
            raise PrivacyBlocked("fixture_invalid_range")
        return {"privacy":VERSION,"approved_sha256":digest(self.text)}

    def evidence(self,start,end):
        self.projection_payload()
        if type(start) is not int or type(end) is not int or not 0<=start<end<=len(self.text):
            raise PrivacyBlocked("invalid_evidence_range")
        return self.text[start:end]


def sanitize_fixture(raw):
    if type(raw) is not str or not 1<=len(raw)<=16000:
        raise PrivacyBlocked("invalid_fixture")
    expected=approved().get(digest(raw))
    if expected is None and digest(raw) in approved_objective29():
        expected=digest(raw)
    if expected is None:
        raise PrivacyBlocked("fixture_not_authorized")
    clean=raw.partition("Datos de contacto:")[0].rstrip()
    if digest(clean)!=expected:
        raise PrivacyBlocked("fixture_redaction_mismatch")
    safe=FixtureNote(clean,(LiteralRange(0,len(clean),0,len(clean)),))
    safe.projection_payload()
    return safe


def sanitize_version(raw,version):
    if version==LEGACY_VERSION:
        return sanitize(raw)
    if version==VERSION:
        return sanitize_fixture(raw)
    raise PrivacyBlocked("unknown_privacy_version")


def verify_literal(version,text,start,end,literal):
    if version==LEGACY_VERSION:
        if sanitize(literal).text!=literal:
            raise PrivacyBlocked("unsafe_evidence")
    elif version==VERSION:
        authorize_clean(text)
        if type(start) is not int or type(end) is not int or not 0<=start<end<=len(text) or text[start:end]!=literal:
            raise PrivacyBlocked("unsafe_evidence")
    else:
        raise PrivacyBlocked("unknown_privacy_version")
