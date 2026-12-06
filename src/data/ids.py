"""Identifier normalisers shared by every part of the project.

Target formats (TEAM_WORKPLAN §2):
- app_id      : 8 digits, no slash or comma ('13264674').
- pgpub       : 11 digits 'YYYYNNNNNNN', as in Lu et al. `citations.parsed` ('20090148965').
- patent      : digits without leading zeros, letter prefix kept for design/reissue/plant
                ('9114971', 'D454139', 'RE38708'), as in Lu et al. `citations.parsed`.
- examiner_key: normalised examiner full name from HUPD metadata (see `examiner_key`).
"""
from __future__ import annotations

import math
import re


def _is_missing(x) -> bool:
    if x is None:
        return True
    if isinstance(x, float) and math.isnan(x):
        return True
    s = str(x).strip()
    return s == "" or s.lower() in ("nan", "none", "<na>", "nat")


def _num_to_str(x) -> str:
    """92691.0 -> '92691' (floats that are whole numbers lose the '.0')."""
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    s = str(x).strip()
    if re.fullmatch(r"\d+\.0+", s):
        s = s.split(".")[0]
    return s


def normalize_app_id(x) -> str | None:
    """USPTO application number -> 8-digit string, or None if it is not one."""
    if _is_missing(x):
        return None
    s = _num_to_str(x)
    if re.search(r"[A-Za-z]", s):
        return None
    digits = re.sub(r"[^0-9]", "", s)
    if not digits or len(digits) > 8:
        return None
    return digits.zfill(8)


_PGPUB_RE = re.compile(r"(?:US)?\s*((?:19|20)\d{2})\s*/?\s*(\d{7})(?![0-9])")


def normalize_pgpub(x) -> str | None:
    """Pre-grant publication number -> 'YYYYNNNNNNN' (11 digits), or None."""
    if _is_missing(x):
        return None
    s = str(x).strip().upper()
    if re.fullmatch(r"\d{11}", s):
        return s
    m = _PGPUB_RE.search(s.replace(" ", ""))
    if not m:
        return None
    return m.group(1) + m.group(2)


_PAT_RE = re.compile(r"^(?:US)?(D|RE|PP|H|T)?0*(\d{1,8})(?:[A-Z]\d?)?$")


def normalize_patent(x) -> str | None:
    """US patent number -> digits without leading zeros (letter prefix kept), or None.

    11-digit strings are publications, not patents, and return None.
    """
    if _is_missing(x):
        return None
    s = _num_to_str(x).upper().replace(",", "").replace(" ", "")
    if re.fullmatch(r"\d{11}", s):
        return None
    m = _PAT_RE.match(s)
    if not m:
        return None
    prefix, num = m.group(1) or "", m.group(2).lstrip("0")
    if not num:
        return None
    return prefix + num


def normalize_examiner_id(x) -> str | None:
    """HUPD JSON examiner_id '92691.0' -> '92691'."""
    if _is_missing(x):
        return None
    s = _num_to_str(x)
    return s if re.fullmatch(r"\d+", s) else None


def normalize_examiner_name(x) -> str | None:
    """'pancholi,  vishal' -> 'PANCHOLI, VISHAL'; periods dropped, spaces collapsed."""
    if _is_missing(x):
        return None
    s = str(x).upper().replace(".", "")
    s = re.sub(r"\s*,\s*", ", ", s)
    s = re.sub(r"\s+", " ", s).strip(" ,")
    return s or None


def examiner_key(full_name, examiner_id=None) -> str | None:
    """The examiner identifier used across the project (DECISIONS.md, 2026-12-06).

    Name first: HUPD metadata carries `examiner_full_name` for every application, so P2 can
    key the examiner history of non-slice applications the same way. `examiner_id` exists only
    in the per-application JSON; it is the fallback ('ID:<n>') when the name is missing.
    """
    name = normalize_examiner_name(full_name)
    if name:
        return name
    eid = normalize_examiner_id(examiner_id)
    return f"ID:{eid}" if eid else None


def normalize_cited_id(parsed) -> tuple[str | None, str]:
    """Lu et al. `citations.parsed` -> (doc id, kind). kind in {'pgpub', 'patent', 'other', 'unparsed'}.

    US documents get the same normalisation as slice.parquet's `pgpub_number` / `patent_number`,
    so the two join. Foreign numbers ('JP 2009025707', 'WO 2007039310') are kept verbatim ('other').
    """
    if _is_missing(parsed):
        return None, "unparsed"
    s = str(parsed).strip().upper()
    if re.fullmatch(r"(?:19|20)\d{9}(?:[A-Z]\d?)?", s):
        return s[:11], "pgpub"
    p = normalize_patent(s)
    if p is not None and re.fullmatch(r"(?:D|RE|PP|H|T)?\d{1,8}", s.lstrip("0") or "0"):
        return p, "patent"
    return s, "other"
