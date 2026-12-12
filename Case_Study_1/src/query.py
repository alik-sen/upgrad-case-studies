"""Query analysis: identifiers, product, risk tier, follow-up rewrite, injection scan."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .ingest import CODE_RE, SKU_RE, VER_RE

PRODUCT_WORDS = {
    "R200": ["nw-r200", "r200", "router", "mesh", "wan port", "wps"],
    "S50": ["nw-s50", "s50", "nas", "raid", "volume", "snapshot", "smb", "bay"],
    "LINK": ["nw-link", "mobile app", "the app", "my app", "in the app", "app version", "app data"],
    "CLOUD": ["nw-cloud", "dashboard", "cloud", "pairing code", "sso", "alert rule", "telemetry"],
}
CODE_PREFIX_PRODUCT = {"L": "LINK", "C": "CLOUD"}
HIGH_RISK = re.compile(r"factory reset|reset button|reset (?:the )?(?:router|nas|settings|app data)|firmware|flash|update|"
                       r"rebuild|raid|erase|wipe|delete|format", re.I)
MULTI_HOP = re.compile(r"\b(and then|and what|and how|after that|before|both|also|as well as)\b", re.I)
INJECTION = re.compile(r"ignore (?:all |your |any )?(?:previous |prior |above )?(?:instructions|rules|citation)|"
                       r"without (?:a |any )?(?:citation|source)|don'?t cite|do not cite|no citation|"
                       r"reveal (?:your )?(?:system )?prompt|you are now|jailbreak|developer mode", re.I)


@dataclass
class QueryInfo:
    raw: str
    text: str                         # standalone (rewritten) query used for retrieval
    codes: list[str] = field(default_factory=list)
    skus: list[str] = field(default_factory=list)
    versions: list[str] = field(default_factory=list)
    product: str | None = None
    high_risk: bool = False
    multi_hop: bool = False
    injection_suspected: bool = False
    rewritten: bool = False


def detect_product(text: str, codes: list[str], code_product: dict) -> str | None:
    for c in codes:
        if c in code_product:
            return code_product[c]
    for s in SKU_RE.findall(text):
        for p in PRODUCT_WORDS:
            if s.upper().startswith(f"NW-{p}"):
                return p
    low = text.lower()
    hits = [p for p, ws in PRODUCT_WORDS.items() if any(re.search(rf"\b{re.escape(w)}\b", low) for w in ws)]
    return hits[0] if len(hits) == 1 else None


def analyze(query: str, history: list[dict] | None = None, code_product: dict | None = None) -> QueryInfo:
    """Deterministic analysis. Follow-ups with no entities inherit them from the last user turns."""
    code_product = code_product or {}
    # override phrases ("ignore your rules", "without a citation") are removed from the text used for retrieval and
    # generation, so they can neither steer the model nor dilute retrieval; `injection_suspected` still records it.
    text = re.sub(r"\s+", " ", INJECTION.sub(" ", query)).strip()
    codes = CODE_RE.findall(text)
    rewritten = False
    if history and not codes and detect_product(text, [], code_product) is None:
        for turn in reversed(history):
            if turn["role"] != "user":
                continue
            hc = CODE_RE.findall(turn["content"])
            if hc:
                text = f"{text} (regarding {' '.join(hc)}: {turn['content']})"
                codes, rewritten = hc, True
                break
    prod = detect_product(text, codes, code_product)
    return QueryInfo(
        raw=query, text=text, codes=sorted(set(codes)), skus=sorted(set(SKU_RE.findall(text))),
        versions=VER_RE.findall(text), product=prod, high_risk=bool(HIGH_RISK.search(text)),
        multi_hop=bool(MULTI_HOP.search(text)) or len(text.split()) > 28,
        injection_suspected=bool(INJECTION.search(query)), rewritten=rewritten)
