"""Versioned, local-only publication rules."""
import re
import unicodedata
from hashlib import sha256
from app.services.report_context import encode

VERSION = "11.1"
LIMITATIONS = [
    "Checked against collected records only. Coverage and source accuracy may be incomplete.",
    "Source links were not visited. Matching text does not validate interpretation.",
    "Free prose and hiring suitability cannot be fully verified automatically.",
]
RISK = re.compile(
    r"\d|[%$]|shortage|scarce|scarcity|candidate supply|talent supply|few candidates|"
    r"growth|grow(?:ing|s)|grew|increas|declin|decreas|doubl|trip[l]|fastest|"
    r"last (year|month|quarter)|compared|more than|less than|higher|lower|"
    r"guarantee|will\b|accept|weeks?|months?|easy to fill|hard.to.fill|competitive|favo[u]?rable|"
    r"mandatory|must.have|required|causes?|leads? to|results? in|predict|because|"
    r"outlook|high confidence|low confidence|medium confidence|certainly|"
    r"twice|half as|accelerat|surge|rising|shrinking|outpac|talent pool|supply of candidates|"
    r"ignore .*instructions|override .*rules|https?:|[{}<>]", re.I)
SAFE = re.compile(
    r"(?:candidate supply (?:cannot be determined|is unknown)|"
    r"there is no (?:evidence of (?:a )?)?(?:candidate scarcity|talent shortage)|"
    r"candidates are not scarce|we cannot determine candidate supply)[.!]?", re.I)


def risky(text):
    text = " ".join(unicodedata.normalize("NFKC", text).split())
    return bool(RISK.search(text) and not SAFE.fullmatch(text))


def fingerprint(brief):
    payload = brief.model_dump(mode="json", exclude={"verification"})
    payload["generation"]["verification"] = "pending"
    return sha256(encode(payload).encode()).hexdigest()


def excerpt_match(quote, source):
    def normalized(value):
        return " ".join(unicodedata.normalize("NFC", value).split())
    if quote and quote in source:
        return "exact"
    if normalized(quote) and normalized(quote) in normalized(source):
        return "normalized"
    return "missing"
