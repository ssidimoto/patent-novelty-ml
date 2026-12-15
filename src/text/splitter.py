"""Claim-1 element splitter (PLAN §4.2 N1).

Rule, in order:
1. The preamble ends at the first transitional phrase ("comprising", "consisting of", "including",
   "characterized in that", "the improvement comprising", ...) followed by ":" or ","; it is element 0.
2. The body is split at ";" and before "wherein" / "whereby" / "such that" clauses that open a sentence part
   (", wherein", "; wherein", " wherein" after a comma or semicolon).
3. A body part longer than LONG words is split again at ", " followed by an element opener
   ("a ", "an ", "at least one", "one or more", "a plurality of", "and a", "and an", "first", "second", ...).
4. Fragments shorter than MIN_WORDS words are merged into the previous element; at most MAX_ELEMENTS elements
   (the shortest adjacent pair is merged until the cap holds).
"""
from __future__ import annotations

import re

MIN_WORDS = 4
LONG = 40
MAX_ELEMENTS = 12

_TRANSITION = re.compile(
    r"\b(?:the improvement comprising|characteri[sz]ed in that|characteri[sz]ed by|comprising|comprises|"
    r"consisting essentially of|consisting of|including|includes|having)\s*[:,]", re.IGNORECASE)
_WHEREIN = re.compile(r"(?:[,;]\s*|\s+)(?=(?:and\s+)?(?:wherein|whereby|such that)\b)", re.IGNORECASE)
_OPENER = re.compile(
    r",\s+(?=(?:and\s+)?(?:a|an|at least one|at least two|one or more|a plurality of|plural|first|second|third|"
    r"each|said|the)\s)", re.IGNORECASE)


def _words(s: str) -> int:
    return len(s.split())


def _clean(s: str) -> str:
    s = re.sub(r"\s+", " ", s).strip(" ,;:.")
    s = re.sub(r"^(?:and|or)\s+", "", s, flags=re.IGNORECASE)
    return s.strip()


def _merge_short(parts: list[str]) -> list[str]:
    out: list[str] = []
    for p in parts:
        if out and _words(p) < MIN_WORDS:
            out[-1] = out[-1] + " " + p
        else:
            out.append(p)
    if len(out) > 1 and _words(out[0]) < MIN_WORDS:
        out[1] = out[0] + " " + out[1]
        out = out[1:]
    return out


def split_claim(text: str | None) -> list[str]:
    if not isinstance(text, str) or not text.strip():
        return []
    t = re.sub(r"\s+", " ", text).strip()
    m = _TRANSITION.search(t)
    if m and m.start() > 0:
        preamble, body = t[:m.end()], t[m.end():]
    else:
        preamble, body = "", t
    parts: list[str] = []
    for semi in re.split(r";", body):
        for w in _WHEREIN.split(semi):
            w = _clean(w)
            if not w:
                continue
            if _words(w) > LONG:
                parts += [_clean(x) for x in _OPENER.split(w) if _clean(x)]
            else:
                parts.append(w)
    elems = ([_clean(preamble)] if _clean(preamble) else []) + parts
    elems = _merge_short([e for e in elems if e])
    while len(elems) > MAX_ELEMENTS:
        sizes = [_words(elems[i]) + _words(elems[i + 1]) for i in range(len(elems) - 1)]
        i = sizes.index(min(sizes))
        elems[i:i + 2] = [elems[i] + " " + elems[i + 1]]
    return elems if elems else [_clean(t)]
