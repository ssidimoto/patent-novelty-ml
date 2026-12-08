"""Model ladder (PLAN §5.3), R6-a text baseline (§4.1) and robustness variants (§5.1), on synthetic data."""
import numpy as np
import pandas as pd
import pytest

from src.data.schema import OUTCOME_PREFIXES
from src.models.ladder import (FAMILIES, available_rungs, design_columns, make_target, run_ladder)
from src.models.text_baseline import fit_text_model, text_scores
from src.models.robustness import random_family_split, drop_flagged, app_level_core


def synthetic(n=2400, seed=0, with_n1=True):
    rng = np.random.default_rng(seed)
    split = rng.choice(["train", "val"], n, p=[0.75, 0.25])
    a1 = rng.normal(0, 1, n)
    logit = 1.5 * a1 + rng.normal(0, 0.5, n)
    y_core = np.where(logit > 0, "102", "103only")
    y_core[rng.random(n) < 0.08] = "noart"
    words = np.where(y_core == "102", "anticipated widget", "obvious combination")
    df = pd.DataFrame({
        "app_id": [f"{i:08d}" for i in range(n)], "split": split,
        "family_id": [f"F{i // 2:08d}" for i in range(n)],
        "examiner_key": rng.integers(0, 80, n).astype(str),
        "filing_date": pd.Timestamp("2011-06-01"),
        "first_ctnf_date": pd.Timestamp("2013-01-01") + pd.to_timedelta(rng.integers(0, 700, n), unit="D"),
        "art_unit": rng.choice(["3731", "3736", "2617", "2643"], n),
        "ipc_main": rng.choice(["A61B", "H04W"], n),
        "claim1_words": rng.integers(40, 300, n).astype(float), "n_claims": rng.integers(1, 30, n),
        "n_indep_claims": rng.integers(1, 4, n), "n_codes": rng.integers(1, 6, n),
        "small_entity": rng.integers(0, 2, n).astype(float), "foreign_priority": rng.integers(0, 2, n).astype(float),
        "pct_371": np.nan,
        "claim1_text": [f"{w} {' '.join(rng.choice(['alpha', 'beta', 'gamma', 'delta'], 5))}" for w in words],
        "y_core": y_core,
        "y103_multi": np.where(y_core == "103only", rng.integers(0, 2, n), np.nan),
        "y102_app": (y_core == "102").astype(int), "y103_app": 1, "oa_flag_any": rng.integers(0, 2, n),
    })
    for c in FAMILIES["R1"] + FAMILIES["R2"] + FAMILIES["R3"] + FAMILIES["R5"]:
        df[c] = rng.normal(0, 1, n)
    if with_n1:
        df["A1"], df["A2"] = a1, a1 + np.abs(rng.normal(0, 0.3, n))
        df["D_emb"], df["D_ipc"] = rng.random(n), rng.random(n)
    return df


def test_targets():
    df = synthetic(200)
    y, keep = make_target(df, "core")
    assert keep.sum() == (df.y_core != "noart").sum() and set(np.unique(y[keep])) <= {0, 1}
    assert (y[keep] == (df.y_core[keep] == "102")).all()
    y, keep = make_target(df, "multi")
    assert (df.y_core[keep] == "103only").all() and df.y103_multi[keep].notna().all()


def test_available_rungs_follow_feature_files():
    assert "M4" in available_rungs(synthetic(200))
    r = available_rungs(synthetic(200, with_n1=False))
    assert "M3" in r and "M4" not in r and "M5" not in r


def test_design_never_contains_outcomes():
    df = synthetic(200)
    for rung in available_rungs(df):
        num, cat = design_columns(df, rung)
        for c in num + cat:
            assert not c.startswith(OUTCOME_PREFIXES), c
            assert c not in ("y_core", "y103_multi", "split", "app_id", "family_id", "examiner_key")


def test_all_nan_columns_are_dropped():
    num, _ = design_columns(synthetic(200), "M0")
    assert "pct_371" not in num and "claim1_words" in num


def test_ladder_detects_planted_signal_m4_vs_m3():
    df = synthetic()
    res = run_ladder(df, train_mask=df.split == "train", eval_mask=df.split == "val", n_boot=200, cv_folds=3)
    t = res["comparisons"].set_index("comparison")
    assert t.loc["M4 vs M3", "ci_low"] > 0.05
    assert res["metrics"].set_index("rung").loc["M4", "auroc"] > 0.85


def test_fit_never_sees_eval_labels():
    df = synthetic(1200)
    tr, ev = df.split == "train", df.split == "val"
    df["exam_maxsim"] = np.random.default_rng(2).normal(0, 1, len(df))      # so that M5 and M6+M5 run too
    r1 = run_ladder(df, tr, ev, n_boot=10, cv_folds=3, with_text=True)
    df2 = df.copy()
    df2.loc[ev, "y_core"] = np.random.default_rng(9).permutation(df2.loc[ev, "y_core"].values)
    r2 = run_ladder(df2, tr, ev, n_boot=10, cv_folds=3, with_text=True)
    assert {"R6-a", "M6", "M0", "M4", "M5", "M6+M5"} <= set(r1["predictions"])
    for k in r1["predictions"]:
        np.testing.assert_allclose(r1["predictions"][k], r2["predictions"][k], err_msg=k)


def test_tfidf_vocabulary_is_fit_on_train_only():
    tr = pd.Series(["alpha beta", "beta gamma", "alpha gamma"] * 10)
    model = fit_text_model(tr, np.array([0, 1, 1] * 10), C=1.0, min_df=1)
    vocab = model.named_steps["tfidf"].vocabulary_
    assert "alpha" in vocab and "zebra" not in vocab
    p = model.predict_proba(pd.Series(["zebra zebra"]))[:, 1]
    assert 0 < p[0] < 1


def test_text_scores_out_of_fold_on_train():
    rng = np.random.default_rng(0)
    n = 600
    text = pd.Series([" ".join(rng.choice([f"w{i}" for i in range(300)], 8)) for _ in range(n)])
    y = rng.integers(0, 2, n)                                       # pure noise
    groups = np.arange(n) // 2
    train = np.arange(n) < 450
    s = text_scores(text, y, train, groups, C=10.0, cv_folds=3, min_df=1)
    from sklearn.metrics import roc_auc_score
    assert roc_auc_score(y[train], s[train]) < 0.62              # in-sample would be ~1.0 on noise
    assert np.isfinite(s).all()


def test_ladder_with_text_stacking():
    df = synthetic(1600)
    res = run_ladder(df, df.split == "train", df.split == "val", n_boot=50, cv_folds=3, with_text=True)
    m = res["metrics"].set_index("rung")
    assert "M6" in m.index and "M6+M5" not in m.index                # M5 needs N4: not available here
    assert m.loc["M6", "auroc"] > 0.9                                 # the words carry the label


# ---------------- robustness ----------------
def test_random_family_split_keeps_families_and_excludes_test():
    df = synthetic(400)
    df.loc[:9, "split"] = "test"
    out = random_family_split(df, val_frac=0.2, seed=0)
    assert "test" not in set(out.split)
    assert out.groupby("family_id").split.nunique().max() == 1
    assert abs((out.split == "val").mean() - 0.2) < 0.05


def test_drop_flagged_and_app_level():
    df = synthetic(300)
    assert (drop_flagged(df).oa_flag_any == 0).all()
    a = app_level_core(df.assign(y102_app=[1, 0, 0] * 100, y103_app=[1, 1, 0] * 100))
    assert list(a.y_core[:3]) == ["102", "103only", "noart"]


def test_text_model_handles_missing_claim_text():
    from src.models.text_baseline import choose_C
    rng = np.random.default_rng(0)
    text = pd.Series([" ".join(rng.choice(["alpha", "beta", "gamma", "delta"], 4)) for _ in range(120)])
    text[::10] = np.nan                                              # claims that could not be parsed
    y = rng.integers(0, 2, 120)
    C, scores = choose_C(text, y, np.arange(120), Cs=(1.0,), cv_folds=3, min_df=1)
    assert C == 1.0 and np.isfinite(scores[1.0])
    s = text_scores(text, y, np.arange(120) < 90, np.arange(120), C=1.0, cv_folds=3, min_df=1)
    assert np.isfinite(s).all()


def test_fixed_effects_can_be_switched_off():
    df = synthetic(300)
    num, cat = design_columns(df, "M0", fixed_effects=False)
    assert cat == [] and "claim1_words" in num
    res = run_ladder(df, df.split == "train", df.split == "val", rungs=["M0"], n_boot=10, cv_folds=3,
                     fixed_effects=False)
    assert len(res["metrics"]) == 1


def test_m6_vs_m0_comparison_is_reported():
    df = synthetic(800)
    res = run_ladder(df, df.split == "train", df.split == "val", rungs=["M0"], n_boot=10, cv_folds=3, with_text=True)
    assert "M6 vs M0" in set(res["comparisons"].comparison)


def test_app_level_core_keeps_unlabelled_rows_missing():
    df = pd.DataFrame({"y_core": ["102", None, "noart"],
                       "y102_app": pd.array([0, pd.NA, 0], dtype="Int64"),
                       "y103_app": pd.array([1, pd.NA, 0], dtype="Int64")})
    a = app_level_core(df)
    assert a.y_core[0] == "103only" and pd.isna(a.y_core[1]) and a.y_core[2] == "noart"


def test_m6_shares_controls_and_fixed_effects_with_m6_plus_m5():
    """M6+M5 vs M6 must isolate the measures: both sides carry R0 + the same fixed effects (PLAN §5.3)."""
    df = synthetic(1200)
    df["exam_maxsim"] = np.random.default_rng(1).normal(0, 1, len(df))      # N4 present -> M5 available
    res = run_ladder(df, df.split == "train", df.split == "val", n_boot=10, cv_folds=3, with_text=True)
    m = res["metrics"].set_index("rung")
    assert {"R6-a", "M6", "M6+M5", "M5"} <= set(m.index)
    assert m.loc["R6-a", "features"] == "r6_text_score" and m.loc["R6-a", "fixed_effects"] == ""
    f6, f65 = set(m.loc["M6", "features"].split(",")), set(m.loc["M6+M5", "features"].split(","))
    f0 = set(m.loc["M0", "features"].split(","))
    assert f6 == f0 | {"r6_text_score"}
    measures = {c for fam in ("R1", "R2", "R3", "R4", "R5", "N1", "N2", "N4") for c in FAMILIES[fam]}
    assert f65 - measures == f6
    assert m.loc["M6", "fixed_effects"] == m.loc["M6+M5", "fixed_effects"] == m.loc["M0", "fixed_effects"] != ""


def test_m6_follows_the_fixed_effects_switch():
    df = synthetic(600)
    res = run_ladder(df, df.split == "train", df.split == "val", rungs=["M0"], n_boot=10, cv_folds=3,
                     with_text=True, fixed_effects=False)
    m = res["metrics"].set_index("rung")
    assert m.loc["M6", "fixed_effects"] == "" and m.loc["M0", "fixed_effects"] == ""


def test_fixed_effects_are_additive_and_unseen_levels_go_to_infrequent():
    from src.models.ladder import FE, _pipeline, add_fixed_effects
    df = add_fixed_effects(synthetic(300))
    assert FE == ["ipc_main", "art_unit_fe", "half_year"] and {"art_unit_fe", "half_year"} <= set(df.columns)
    num, cat = design_columns(df, "M0")
    assert cat == FE
    tr = pd.DataFrame({"x": [0.0] * 18, "c": ["a"] * 10 + ["b"] * 2 + ["d"] * 6})
    pipe = _pipeline(["x"], ["c"]).fit(tr, [0, 1] * 9)
    enc = pipe.named_steps["pre"].named_transformers_["cat"]
    rare, unseen = enc.transform(pd.DataFrame({"c": ["b"]})), enc.transform(pd.DataFrame({"c": ["zz"]}))
    assert (rare.toarray() == unseen.toarray()).all() and unseen.sum() == 1


def test_fe_coverage_is_reported():
    df = synthetic(600)
    res = run_ladder(df, df.split == "train", df.split == "val", rungs=["M0"], n_boot=10, cv_folds=3)
    cov = res["fe_coverage"]
    assert set(cov) >= {"art_unit_fe", "half_year"} and all(0 <= v <= 1 for v in cov.values())


def test_family_with_no_training_values_is_not_available():
    df = synthetic(1200)
    for c in FAMILIES["N1"]:
        df[c] = np.nan
    assert "M4" not in available_rungs(df) and "M3" in available_rungs(df)
    df.loc[df.split == "val", "A1"] = 0.3                     # values in eval rows only: still unavailable
    assert "M4" not in available_rungs(df, rows=(df.split == "train").to_numpy())
    res = run_ladder(df, df.split == "train", df.split == "val", n_boot=10, cv_folds=3)
    assert "M4 vs M3" not in set(res["comparisons"].comparison) and "M4" not in set(res["metrics"].rung)


def test_faom_art_target():
    df = pd.DataFrame({"y_core": ["102", None, "noart", "103only", "102"],
                       "y_faom3": ["102", "none", "none", None, "102"],
                       "restriction_before_faom": [False, False, False, False, True]})
    y, keep = make_target(df, "faom_art")
    # a restriction before the first action leaves claim 1's status unknown for allowances: excluded for every
    # first-action type, so that the selection does not depend on y (review finding)
    assert list(keep) == [True, True, True, False, False] and list(y[keep]) == [1, 0, 0]


def test_faom_art_fixed_effects_do_not_come_from_lu_first_ctnf():
    """Review finding: first-action allowances have no CTNF in Lu, so Lu's art unit and first-CTNF half-year are
    'NA' exactly for y = 0 rows. faom_art takes the application-level art unit and the first-action date."""
    from src.models.ladder import add_fixed_effects
    df = pd.DataFrame({"ipc_main": ["A61B"] * 3, "art_unit": ["3731", None, "3731"],
                       "art_unit_app": ["3731", "3736", "3731"],
                       "first_ctnf_date": pd.to_datetime(["2013-02-01", None, "2013-08-01"]),
                       "faom_date": pd.to_datetime(["2013-01-25", "2013-03-01", "2013-07-20"]),
                       "faom_mail_date": pd.to_datetime(["2013-02-01", "2013-03-05", None])})
    d = add_fixed_effects(df, target="faom_art")
    assert list(d.art_unit_fe) == ["3731", "3736", "3731"] and list(d.half_year) == ["2013H1", "2013H1", "2013H2"]
    core = add_fixed_effects(df)                                 # core rows all have a first CTNF in Lu
    assert core.art_unit_fe.iloc[1] == "NA" and core.half_year.iloc[1] == "NA"


def test_run_ladder_faom_art_has_no_label_driven_missing_level():
    from src.eval.leakage import missingness_by_class
    from src.models.ladder import FE, add_fixed_effects
    df = synthetic(1200)
    rng = np.random.default_rng(1)
    alw = rng.random(len(df)) < 0.15                             # first-action allowances: no CTNF in Lu
    df["y_faom3"] = np.where(alw, "none", np.where(df.y_core == "noart", "none", df.y_core))
    df["restriction_before_faom"] = False
    df["faom_date"] = df["first_ctnf_date"]
    df["faom_mail_date"] = df["first_ctnf_date"]
    df.loc[alw, ["first_ctnf_date", "art_unit"]] = None
    df["art_unit_app"] = rng.choice(["3731", "3736", "2617", "2643"], len(df))
    y, keep = make_target(df, "faom_art")
    d = add_fixed_effects(df, target="faom_art")
    gaps = missingness_by_class(d[keep], FE, y[keep])
    assert gaps["gap"].max() < 0.05
    leaky = missingness_by_class(add_fixed_effects(df)[keep], FE, y[keep])          # the old design
    assert leaky.set_index("column").loc["half_year", "gap"] > 0.1
    res = run_ladder(df, df.split == "train", df.split == "val", target="faom_art", rungs=["M0"], n_boot=10, cv_folds=3)
    assert res["metrics"].set_index("rung").loc["M0", "auroc"] < 0.8


def test_faom_art_requires_the_restriction_flag():
    """The one-shot test run must not silently change the target definition."""
    df = pd.DataFrame({"y_core": ["102"], "y_faom3": ["102"]})
    with pytest.raises(KeyError):
        make_target(df, "faom_art")
