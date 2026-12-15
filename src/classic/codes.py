"""IPC code parsing for the classic measures (PLAN §4.1 R1/R2, threat 13).

Scheme. HUPD `ipcr_labels` and the slice's `ipc_codes` are the same raw strings (checked: identical for all
26,810 slice applications): ", "-separated IPC symbols with the space and the slash removed, e.g. `A61B50245`
for "A61B 5/0245" and `G06Q3002` for "G06Q 30/02". We use IPC for focal and prior documents alike (one
scheme, threat 13): CPC is ~0% before 2012 in HUPD.

Subgroup level (`_sg`). The full normalized code string (stripped, upper case). It needs no parsing.

Main-group level (`_mg`). The split between main group and subgroup is lost in the unpadded string:
`A61B1734` is A61B 17/34 or A61B 1/734; `G01N33567` is G01N 3/3567 or 33/567. A code is
S (4-char subclass) + D (digits). A candidate split takes the first a digits as the main group and the rest as
the subgroup. `MainGroupParser` resolves it from a vocabulary of *observed* code strings, in this order:

  0. Admissible splits: the main group does not start with '0'; the subgroup has ≥ 2 digits; a subgroup of
     ≥ 3 digits does not end in '0' (IPC subgroup numbers behave like decimals, so /200 would equal /20;
     checked on HUPD: 199 of 6.8M unambiguous code occurrences violate it); main groups have 1-3 digits,
     4 only if the head (rule 1) is observed.
  1. Head rule: keep splits whose main-group head S + mg + "00" (e.g. `A61B1700` = A61B 17/00) is observed.
  2. Parent rule: among those, drop splits whose subgroup has ≥ 3 digits and whose 2-digit parent
     S + mg + sg[:2] is unobserved (inserted subgroups such as 5/0245 sit under 5/02), unless that drops all.
  3. Tie: if several splits remain, take the shortest subgroup (2-digit subgroups are the most common).
  4. Fallback: no admissible split has an observed head -> the last two digits are the subgroup (if that
     split is admissible), else the admissible split (a ≤ 3) with the shortest subgroup, else
     a = min(len(D) - 2, 3).
  Strings that are not S + ≥ 3 digits are their own main group ("malformed"; 1 string in HUPD).

The vocabulary is built from documents published before the R2 cutoff (2011-01-01), i.e. before every focal
filing date, so the parse itself uses no information from after any tᵢ. Main groups added in later IPC
editions (e.g. A61B 50/00, 2016) are then absent, which removes some false ties (A61B5055 -> 5/055).
Known misses of the tie rule (by IPC knowledge): H04M1725 is 1/725, the rule says 17/25. The parse is a
deterministic function of the string, so a wrong split coarsens focal and prior documents identically:
`_mg` features stay internally consistent and `_sg` features are unaffected.
"""
from __future__ import annotations

import re
from collections.abc import Iterable

IPC_RE = re.compile(r"^([A-H]\d\d[A-Z])(\d{3,})$")
RULES = ("unique", "parent", "tie", "fallback", "malformed")


def normalize_code(code: str) -> str:
    return str(code).strip().upper()


def split_codes(labels) -> list[str]:
    """`ipcr_labels` string ("A61B507, G06Q3002") or a list of codes -> de-duplicated list, order kept."""
    if labels is None:
        return []
    if isinstance(labels, str):
        items = labels.split(",")
    else:
        try:
            items = list(labels)
        except TypeError:          # NaN / float
            return []
    return list(dict.fromkeys(c for c in (normalize_code(x) for x in items) if c))


def main_group_key(subclass: str, mg: str) -> str:
    """Readable, unambiguous main-group key: 'A61B 17'."""
    return f"{subclass} {mg}"


class MainGroupParser:
    """Resolve the main group of unpadded IPC codes from a vocabulary of observed code strings (see module doc)."""

    def __init__(self, vocabulary: Iterable[str]):
        self.vocab = {normalize_code(c) for c in vocabulary}
        self._cache: dict[str, tuple[str, str, str]] = {}

    @staticmethod
    def _admissible(D: str, a: int) -> bool:
        mg, sg = D[:a], D[a:]
        if not mg or mg[0] == "0" or len(sg) < 2:
            return False
        if len(sg) >= 3 and sg[-1] == "0":
            return False
        return True

    def parse(self, code: str) -> tuple[str, str, str]:
        """-> (main_group_key, subgroup, rule)."""
        code = normalize_code(code)
        hit = self._cache.get(code)
        if hit is not None:
            return hit
        m = IPC_RE.match(code)
        if not m:
            out = (code, "", "malformed")
            self._cache[code] = out
            return out
        S, D = m.group(1), m.group(2)
        adm = [a for a in range(1, 5) if self._admissible(D, a)]
        heads = [a for a in adm if S + D[:a] + "00" in self.vocab]      # a = 4 survives only here
        if heads:
            if len(heads) == 1:
                a, rule = heads[0], "unique"
            else:
                par = [a for a in heads if len(D) - a == 2 or S + D[:a] + D[a:a + 2] in self.vocab]
                if len(par) == 1:
                    a, rule = par[0], "parent"
                else:
                    a, rule = max(par or heads), "tie"          # largest a = shortest subgroup
        else:
            rule = "fallback"
            short = [a for a in adm if a <= 3]
            if len(D) - 2 in short:
                a = len(D) - 2
            elif short:
                a = max(short)
            else:
                a = min(len(D) - 2, 3)
        out = (main_group_key(S, D[:a]), D[a:], rule)
        self._cache[code] = out
        return out

    def main_group(self, code: str) -> str:
        return self.parse(code)[0]

    def main_groups(self, codes) -> list[str]:
        """List of codes -> de-duplicated list of main-group keys (order of first appearance)."""
        return list(dict.fromkeys(self.main_group(c) for c in codes))

    def mapping(self, codes: Iterable[str]) -> dict[str, tuple[str, str, str]]:
        return {c: self.parse(c) for c in {normalize_code(x) for x in codes}}
