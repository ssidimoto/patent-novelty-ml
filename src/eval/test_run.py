"""The one test-set run (PLAN §5.1 "locked test set"; TEAM_WORKPLAN §3 "Test-set run").

This is the ONLY code that reads data/locked/. It refuses unless
  1. PREREGISTRATION.md exists and has exactly one "Status:" line, and that line is "Status: FROZEN";
  2. the caller passes the exact confirmation phrase (see scripts/run_test.py);
  3. reports/test_run/ does not exist yet (the test set is evaluated once).
It creates reports/test_run/STARTED.json BEFORE reading anything locked, so a crash or Ctrl-C still blocks a rerun.
Every pre-registered analysis comes out of this one call: targets core and multi; pooled, per IPC subclass
and per filing quarter (PLAN §5.4 "across subclasses and test months"), all from the same fitted models.
Models are refit on train + val with the same procedure as on validation, then scored on test.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path

import pandas as pd

from src.models.frame import load_frame
from src.models.ladder import make_target, results_by_subset, run_ladder

CONFIRM_PHRASE = "I-HAVE-PREREGISTERED-AND-RUN-THE-TEST-SET-ONCE"
TARGETS = ("core", "multi")     # Gate G1 = NO-GO: faom_art is not pre-registered. A target with no labelled rows is skipped


class TestRunRefused(RuntimeError):
    __test__ = False      # not a pytest test class


def _out(root: Path) -> Path:
    return root / "reports" / "test_run"


def guard(root, confirm: str) -> Path:
    root = Path(root)
    pre = root / "PREREGISTRATION.md"
    if not pre.exists():
        raise TestRunRefused("PREREGISTRATION.md not found: pre-register before the test run")
    status = re.findall(r"^Status:[ \t]*(.*?)[ \t]*$", pre.read_text(), flags=re.MULTILINE)
    if status != ["FROZEN"]:
        raise TestRunRefused(f"PREREGISTRATION.md needs exactly one 'Status: FROZEN' line (found Status lines: {status})")
    if confirm != CONFIRM_PHRASE:
        raise TestRunRefused("wrong or missing --confirm phrase (see the docstring of scripts/run_test.py)")
    if _out(root).exists():
        raise TestRunRefused(f"the test set was already run (or a run started): {_out(root)} exists; results are frozen")
    return pre


def run_test_once(root, confirm: str, n_boot: int = 2000, cv_folds: int = 5, with_text: bool = True) -> Path:
    root = Path(root)
    pre = guard(root, confirm)
    out = _out(root)
    out.mkdir(parents=True, exist_ok=False)                  # exclusive: a concurrent second run fails here
    sha = hashlib.sha256(pre.read_bytes()).hexdigest()
    (out / "STARTED.json").write_text(json.dumps({"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
                                                  "preregistration_sha256": sha}, indent=2))
    test_labels = pd.read_parquet(root / "data" / "locked" / "labels_test.parquet")
    df = load_frame(root, extra_labels=test_labels)
    train = df["split"].isin(["train", "val"]).to_numpy()
    test = (df["split"] == "test").to_numpy()
    mets, comps, n_lab = [], [], {}
    for target in TARGETS:
        _, keep = make_target(df, target)
        if not (keep & train).any() or not (keep & test).any():
            continue
        res = run_ladder(df, train, test, target=target, n_boot=n_boot, cv_folds=cv_folds, with_text=with_text)
        ev = df.iloc[res["eval_index"]]
        quarter = pd.to_datetime(ev["filing_date"]).dt.to_period("Q").astype(str).to_numpy()
        for by, values in (("subclass", ev["ipc_main"].to_numpy()), ("filing_quarter", quarter)):
            m, c = results_by_subset(res, values, n_boot=n_boot)
            if by != "subclass":                                   # pooled once is enough
                m, c = m[m.subset != "pooled"], c[c.subset != "pooled"]
            mets.append(m.assign(target=target, by=by)); comps.append(c.assign(target=target, by=by))
        n_lab[target] = int(len(res["y_eval"]))
    pd.concat(mets, ignore_index=True).to_csv(out / "metrics_test.csv", index=False)
    pd.concat(comps, ignore_index=True).to_csv(out / "comparisons_test.csv", index=False)
    info = {"timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"), "targets": list(n_lab),
            "preregistration_sha256": sha, "n_test_labelled": n_lab, "n_boot": n_boot, "cv_folds": cv_folds}
    (out / "run_info.json").write_text(json.dumps(info, indent=2))
    return out
