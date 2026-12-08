"""The test-set run (TEAM_WORKPLAN §2.2 "test lock"; PLAN §5.1): guarded, once, only reader of data/locked/.
Toy project folders only: the real test set is never touched by the test suite."""
import inspect
import json

import numpy as np
import pandas as pd
import pytest

import src.eval.test_run as test_run
import src.models.frame as frame
from src.eval.test_run import TestRunRefused, guard, run_test_once, CONFIRM_PHRASE


def _project(root, n=400, seed=0, with_g1=False):
    rng = np.random.default_rng(seed)
    (root / "data" / "processed").mkdir(parents=True)
    (root / "data" / "locked").mkdir(parents=True)
    split = np.where(np.arange(n) < 250, "train", np.where(np.arange(n) < 300, "val", "test"))
    sl = pd.DataFrame({"app_id": [f"{i:08d}" for i in range(n)], "split": split,
                       "family_id": [f"F{i:08d}" for i in range(n)], "examiner_key": rng.integers(0, 30, n).astype(str),
                       "filing_date": np.where(np.arange(n) < 300, pd.Timestamp("2011-06-01"),
                                               np.where(np.arange(n) % 2 == 0, pd.Timestamp("2012-08-01"),
                                                        pd.Timestamp("2012-11-01"))),
                       "first_ctnf_date": pd.Timestamp("2013-01-01"),
                       "art_unit": "3731", "art_unit_app": "3731",
                       "ipc_main": np.where(np.arange(n) % 2 == 0, "A61B", "H04W"),
                       "claim1_words": rng.integers(40, 200, n).astype(float),
                       "n_claims": rng.integers(1, 20, n), "n_indep_claims": 1, "n_codes": 2, "small_entity": 0.0,
                       "foreign_priority": 0.0, "pct_371": np.nan,
                       "claim1_text": [" ".join(rng.choice(["alpha", "beta", "gamma", "delta", "probe", "radio"], 4))
                                       for _ in range(n)]})
    y = np.where(sl.claim1_words > 120, "102", "103only")
    multi = np.where(y == "103only", (rng.random(n) < 0.6).astype(float), np.nan)
    lab = pd.DataFrame({"app_id": sl.app_id, "split": split, "y_core": y, "y103_multi": multi,
                        "oa_flag_any": 0, "y102_app": 0, "y103_app": 1})
    if with_g1:
        lab["y_faom3"] = np.where(rng.random(n) < 0.3, "none", y)
        lab["faom_date"] = lab["faom_mail_date"] = pd.Timestamp("2013-01-01")
        lab["restriction_before_faom"] = False
    sl.to_parquet(root / "data" / "processed" / "slice.parquet")
    lab[lab.split != "test"].to_parquet(root / "data" / "processed" / "labels.parquet")
    lab[lab.split == "test"].to_parquet(root / "data" / "locked" / "labels_test.parquet")
    return root


def _prereg(root, status="FROZEN", text=None):
    body = text if text is not None else f"# Pre-registration\nStatus: {status}\n\n## Primary comparisons\n1. M2 vs M0\n"
    (root / "PREREGISTRATION.md").write_text(body)


def test_refuses_without_preregistration(tmp_path):
    _project(tmp_path)
    with pytest.raises(TestRunRefused, match="PREREGISTRATION"):
        guard(tmp_path, CONFIRM_PHRASE)


def test_refuses_with_draft_preregistration(tmp_path):
    _project(tmp_path); _prereg(tmp_path, "DRAFT")
    with pytest.raises(TestRunRefused, match="FROZEN"):
        guard(tmp_path, CONFIRM_PHRASE)


@pytest.mark.parametrize("text", ["Status: DRAFT\nStatus: FROZEN\n", "Status:\nFROZEN\n", "Status: FROZEN-ish\n"])
def test_status_line_must_be_unique_and_exact(tmp_path, text):
    _project(tmp_path); _prereg(tmp_path, text=text)
    with pytest.raises(TestRunRefused, match="Status"):
        guard(tmp_path, CONFIRM_PHRASE)


def test_refuses_without_confirmation_and_hides_the_phrase(tmp_path):
    _project(tmp_path); _prereg(tmp_path)
    with pytest.raises(TestRunRefused, match="confirm") as e:
        guard(tmp_path, "yes")
    assert CONFIRM_PHRASE not in str(e.value)


def test_runs_once_then_refuses(tmp_path):
    _project(tmp_path); _prereg(tmp_path)
    out = run_test_once(tmp_path, CONFIRM_PHRASE, n_boot=20, cv_folds=2)
    info = json.loads((out / "run_info.json").read_text())
    assert info["n_test_labelled"]["core"] == 100 and len(info["preregistration_sha256"]) == 64
    m = pd.read_csv(out / "metrics_test.csv")
    assert "M0" in set(m.rung) and m.auroc.between(0, 1).all()
    # every pre-registered analysis comes out of this one call: both targets, pooled and per subclass
    assert set(m.target) == {"core", "multi"}
    assert set(m[m.by == "subclass"].subset) == {"pooled", "A61B", "H04W"}
    assert set(m[m.by == "filing_quarter"].subset) == {"2012Q3", "2012Q4"}      # PLAN §5.4 "test months"
    with pytest.raises(TestRunRefused, match="already"):
        run_test_once(tmp_path, CONFIRM_PHRASE, n_boot=20, cv_folds=2)


def test_marker_is_written_before_the_locked_read(tmp_path, monkeypatch):
    """A crash after the locked labels were read must still block a second run."""
    _project(tmp_path); _prereg(tmp_path)

    def boom(*a, **k):
        assert (tmp_path / "reports" / "test_run" / "STARTED.json").exists()
        raise KeyboardInterrupt

    monkeypatch.setattr(test_run, "run_ladder", boom)
    with pytest.raises(KeyboardInterrupt):
        run_test_once(tmp_path, CONFIRM_PHRASE, n_boot=20, cv_folds=2)
    with pytest.raises(TestRunRefused, match="already"):
        run_test_once(tmp_path, CONFIRM_PHRASE, n_boot=20, cv_folds=2)


def test_frame_never_reads_locked(tmp_path, monkeypatch):
    _project(tmp_path)
    seen = []
    real = pd.read_parquet
    monkeypatch.setattr(frame.pd, "read_parquet", lambda p, *a, **k: seen.append(str(p)) or real(p, *a, **k))
    df = frame.load_frame(tmp_path)
    assert not any("/data/locked/" in s for s in seen)
    assert df[df.split == "test"].y_core.isna().all()                  # test rows have no labels in the frame
    assert "locked" not in inspect.getsource(frame).replace("never reads data/locked", "")
    extra = pd.DataFrame({"app_id": ["00000399"], "y_core": ["102"]})
    df2 = frame.load_frame(tmp_path, extra_labels=extra)
    assert df2.set_index("app_id").loc["00000399", "y_core"] == "102"


def test_g1_target_is_not_in_the_test_run(tmp_path):
    """Gate G1 = NO-GO (DECISIONS.md, 2026-12-08): faom_art is not pre-registered, even when the labels carry it."""
    _project(tmp_path, with_g1=True); _prereg(tmp_path)
    out = run_test_once(tmp_path, CONFIRM_PHRASE, n_boot=20, cv_folds=2)
    m = pd.read_csv(out / "metrics_test.csv")
    assert set(m.target) == {"core", "multi"}
    info = json.loads((out / "run_info.json").read_text())
    assert "faom_art" not in info["n_test_labelled"]
