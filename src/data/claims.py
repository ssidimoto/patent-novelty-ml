"""Parse the HUPD `claims` string (all claims of the pre-grant publication in one string).

A claim boundary is a number followed by "." or ")" ("12. ", "12 . ", "12) ", or a range "1-15. ", "1.-15. ", "1 to 15. ")
that (a) is preceded by whitespace or the start of the text, (b) is followed by an upper-case
letter or "(" and (c) continues the numbering (next = previous + 1). Rule (c) stops false splits
on "claim 1." or "a ratio of 2. 5"; a missing number makes the parse stop early (conservative).

Claims can be cancelled in the publication by a preliminary amendment ("1-15. (canceled) 16. ...").
Then the publication has no claim 1 text, while the office action's "claim 1" refers to the
cancelled claim, so such rows are flagged (`claim1_cancelled_in_pub`) and leave the core contrast.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

_BOUNDARY = re.compile(
    r"(?:(?<=\s)|^)(\d{1,3})(?:\.?\s*(?:-|–|to)\s*(\d{1,3}))?\s*[.)]\s*(?=[A-Z(\"“])"
)
_STATUS = re.compile(r"^\(([^()]{1,40})\)\s*")
_CANCEL_WORDS = ("cancel", "delete")
_DEPENDENT = re.compile(
    r"\bclaims?\s*\d"
    r"|\b(?:preceding|previous|foregoing|above|aforementioned|prior)\s+claims?\b",
    re.IGNORECASE,
)


@dataclass
class Claim:
    num: int
    text: str
    cancelled: bool
    dependent: bool


def _clean(text: str) -> tuple[str, bool]:
    t = text.strip()
    cancelled = False
    m = _STATUS.match(t)
    if m:
        status = m.group(1).lower()
        if any(w in status for w in _CANCEL_WORDS):
            cancelled = True
        t = t[m.end():].strip()
    if not t and not cancelled:
        return t, False
    if re.fullmatch(r"(?i)(?:canceled|cancelled|deleted)\.?", t):
        cancelled = True
    return t, cancelled


def parse_claims(s) -> list[Claim]:
    if s is None or not isinstance(s, str) or not s.strip():
        return []
    accepted: list[tuple[int, int, int, int]] = []   # (lo, hi, match_start, text_start)
    expected = 1
    for m in _BOUNDARY.finditer(s):
        lo = int(m.group(1))
        hi = int(m.group(2)) if m.group(2) else lo
        if lo != expected or hi < lo:
            continue
        accepted.append((lo, hi, m.start(), m.end()))
        expected = hi + 1
    out: list[Claim] = []
    for i, (lo, hi, _, t0) in enumerate(accepted):
        t1 = accepted[i + 1][2] if i + 1 < len(accepted) else len(s)
        text, cancelled = _clean(s[t0:t1])
        dependent = (not cancelled) and bool(_DEPENDENT.search(text))
        for n in range(lo, hi + 1):
            out.append(Claim(n, "" if cancelled else text, cancelled, dependent))
    return out


def claim_stats(s) -> dict:
    """R0 claim controls and the claim-1 text for one application."""
    cl = parse_claims(s)
    live = [c for c in cl if not c.cancelled]
    c1 = cl[0] if cl and cl[0].num == 1 else None
    c1_text = c1.text if (c1 is not None and not c1.cancelled and c1.text) else None
    return {
        "n_claims": len(live),
        "n_indep_claims": sum(not c.dependent for c in live),
        "claim1_text": c1_text,
        "claim1_words": len(c1_text.split()) if c1_text else None,
        "claim1_cancelled_in_pub": bool(c1 is not None and c1.cancelled),
        "first_live_claim": live[0].num if live else None,
        "claims_parse_ok": c1 is not None,
    }
