"""The model ladder and its primary comparisons.

Every rung adds a feature family to the previous one. A rung runs only if the feature files that feed it
are present (P2: features_classic.parquet, P3: features_text.parquet); missing rungs are skipped.
All rungs share the fixed effects of R0: subclass, art unit x half-year of the first CTNF, first-CTNF year.

Model: logistic regression (standardised numeric features with median imputation + missing indicators,
one-hot fixed effects), C chosen by cross-validation on the TRAINING rows only, grouped by family.
Evaluation: metrics on the evaluation rows with a bootstrap clustered by examiner; paired ΔAUROC.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.data.schema import R0_CONTROLS
from src.eval.bootstrap import metric_ci, paired_delta
from src.eval.metrics import binary_metrics

FAMILIES = {
    "R0": list(R0_CONTROLS),
    "R1": ["fleming_comp_fam_mg", "fleming_comp_fam_sg", "fleming_comb_fam_mg", "fleming_comb_fam_sg", "cum_comb_usage"],
    "R2": ["atypicality", "peculiarity"],
    "R3": ["arts_new_word", "arts_new_bigram", "arts_new_word_comb"],
    "R4": ["kelly_bs"],
    "R5": ["maxsim", "top10_mean", "density"],
    "N1": ["A1", "A2", "D_emb", "D_ipc"],
    "N2": ["elem_atypicality"],
    "N4": ["exam_maxsim"],
    "N5": ["exam_loo_102", "exam_loo_103", "au_loo_102", "au_loo_103"],
}
OPTIONAL = {"R4", "N2"}            # used when present, never required
RUNGS = {
    "M0": ["R0"],
    "M1": ["R0", "R1"],
    "M2": ["R0", "R1", "R2", "R3", "R4"],
    "M3": ["R0", "R1", "R2", "R3", "R4", "R5"],
    "M4": ["R0", "R1", "R2", "R3", "R4", "R5", "N1", "N2"],
    "M5": ["R0", "R1", "R2", "R3", "R4", "R5", "N1", "N2", "N4"],
    "M7": ["R0", "R1", "R2", "R3", "R4", "R5", "N1", "N2", "N4", "N5"],
}
# Additive fixed effects (review finding: art unit x half-year had 915 levels for 11.8k training rows and
# 5.5% of validation rows fell in a level unseen in training). "interaction" keeps the original art unit x half-year.
FE = ["ipc_main", "art_unit_fe", "half_year"]
FE_INTERACTION = ["ipc_main", "au_half"]
MIN_LEVEL = 5          # levels with fewer training rows (and unseen levels) share one "infrequent" column
# Primary list as frozen in the pre-registration (2026-12-15, PREREGISTRATION.md in commit d5f6bd2). The initial plan had M4 vs M3 and M5 vs M4: Gate G2 = NO-GO
# (fallback: whole-claim maxsim, so M3 vs M2 replaces M4 vs M3) and Gate G3 = NO-GO (M5 vs M4 is not added) moved
# them to secondary. M7 vs M5 was promoted from secondary after the validation results (disclosed in the prereg).
# The rung composition is unchanged: the models are the ones validated.
PRIMARY = [("M2", "M0"), ("M3", "M2"), ("M6+M5", "M6"), ("M7", "M5")]
SECONDARY = [("M1", "M0"), ("M2", "M1"), ("M4", "M3"), ("M5", "M4"), ("M6+M5", "M5"), ("M6", "M0"),
             ("M6", "R6-a")]
TEXT_COL = "r6_text_score"


def add_fixed_effects(df: pd.DataFrame, target: str = "core") -> pd.DataFrame:
    """Art unit and half-year of the decision being predicted. core / multi: Lu's first CTNF (every labelled row
    has one). faom_art: the application-level art unit and the first action on the merits, because first-action
    allowances have no CTNF in Lu: Lu-based columns would be 'NA' exactly for y = 0 rows (review finding)."""
    d = df.copy()
    if target == "faom_art":
        mail = pd.to_datetime(d["faom_mail_date"]) if "faom_mail_date" in d else pd.Series(pd.NaT, index=d.index)
        fc = mail.fillna(pd.to_datetime(d["faom_date"]))
        au = d["art_unit_app"]
    else:
        fc = pd.to_datetime(d["first_ctnf_date"])
        au = d["art_unit"]
    half = fc.dt.year.astype("Int64").astype(str) + "H" + np.where(fc.dt.month <= 6, "1", "2")
    half = half.where(fc.notna(), "NA")
    d["art_unit_fe"] = au.astype("string").fillna("NA").astype(str)
    d["half_year"] = half.astype(str)
    d["au_half"] = d["art_unit_fe"] + "_" + d["half_year"]
    d["ipc_main"] = d["ipc_main"].astype(str)
    return d


def make_target(df: pd.DataFrame, kind: str = "core"):
    """Returns (y, keep). core: §102 (1) vs §103-only (0), noart dropped. multi: within §103-only, y103_multi."""
    if kind == "core":
        keep = df["y_core"].isin(["102", "103only"]).to_numpy()
        y = (df["y_core"] == "102").astype(float).to_numpy()
    elif kind == "faom_art":      # G1: prior-art rejection of claim 1 at the first action on the merits vs none
        keep = df["y_faom3"].notna().to_numpy() if "y_faom3" in df else np.zeros(len(df), bool)
        if "y_faom3" in df:                    # restriction first: claim 1 may be withdrawn -> dropped for all types
            if "restriction_before_faom" not in df:
                raise KeyError("faom_art needs restriction_before_faom (labels.parquet G1 columns)")
            keep = keep & ~df["restriction_before_faom"].astype("boolean").fillna(False).to_numpy(dtype=bool)
        y = df["y_faom3"].isin(["102", "103only"]).astype(float).to_numpy() if "y_faom3" in df else np.zeros(len(df))
    elif kind == "multi":
        keep = ((df["y_core"] == "103only") & df["y103_multi"].notna()).to_numpy()
        y = pd.to_numeric(df["y103_multi"], errors="coerce").to_numpy(dtype=float)
    else:
        raise ValueError(kind)
    y = np.where(keep, y, np.nan)
    return y, keep


def _rows(df, rows):
    return df if rows is None else df.loc[np.asarray(rows, dtype=bool)]


def _family_present(df, fam, rows=None) -> bool:
    """All columns exist and at least one has a value in `rows` (the training rows): a placeholder family of
    all-missing columns must not pass as a rung that adds nothing (review finding)."""
    if not all(c in df.columns for c in FAMILIES[fam]):
        return False
    return bool(_rows(df, rows)[FAMILIES[fam]].notna().any().any())


def available_rungs(df: pd.DataFrame, rows=None) -> list[str]:
    return [r for r, fams in RUNGS.items() if all(_family_present(df, f, rows) for f in fams if f not in OPTIONAL)]


def _fe_columns(fixed_effects) -> list[str]:
    if fixed_effects is True or fixed_effects == "additive":
        return list(FE)
    if fixed_effects == "interaction":
        return list(FE_INTERACTION)
    if not fixed_effects:
        return []
    raise ValueError(fixed_effects)


def design_columns(df: pd.DataFrame, rung: str, fixed_effects=True, rows=None) -> tuple[list[str], list[str]]:
    num = []
    for f in RUNGS[rung]:
        if f in OPTIONAL and not _family_present(df, f, rows):
            continue
        num += FAMILIES[f]
    r = _rows(df, rows)
    num = [c for c in num if c in df.columns and r[c].notna().any()]
    return num, _fe_columns(fixed_effects)


def _pipeline(num, cat, model="lr", C=1.0, seed=0):
    pre = ColumnTransformer([
        ("num", Pipeline([("imp", SimpleImputer(strategy="median", add_indicator=True)),
                          ("sc", StandardScaler())]), num),
        ("cat", OneHotEncoder(handle_unknown="infrequent_if_exist", min_frequency=MIN_LEVEL), cat),
    ])
    if model == "lr":
        clf = LogisticRegression(C=C, max_iter=5000, solver="lbfgs")
    else:
        from lightgbm import LGBMClassifier
        clf = LGBMClassifier(n_estimators=300, learning_rate=0.05, num_leaves=15, min_child_samples=40,
                             subsample=0.8, subsample_freq=1, colsample_bytree=0.8, random_state=seed, verbose=-1)
    return Pipeline([("pre", pre), ("clf", clf)])


def fit_rung(df, num, cat, y, train_idx, groups, model="lr", Cs=(0.01, 0.1, 1.0, 10.0), cv_folds=5, seed=0):
    X = df[num + cat].copy()
    for c in cat:
        X[c] = X[c].astype(str)
    Xtr, ytr = X.iloc[train_idx], y[train_idx].astype(int)
    if model == "lr":
        gs = GridSearchCV(_pipeline(num, cat, "lr"), {"clf__C": list(Cs)}, scoring="roc_auc",
                          cv=GroupKFold(n_splits=cv_folds), n_jobs=1)
        gs.fit(Xtr, ytr, groups=groups[train_idx])
        return gs.best_estimator_, gs.best_params_["clf__C"]
    est = _pipeline(num, cat, "lgbm", seed=seed).fit(Xtr, ytr)
    return est, np.nan


def run_ladder(df: pd.DataFrame, train_mask, eval_mask, target: str = "core", rungs=None, n_boot: int = 2000,
               cv_folds: int = 5, with_text: bool = False, text_C: float | None = None, model: str = "lr",
               seed: int = 0, fixed_effects=True) -> dict:
    d = add_fixed_effects(df, target).reset_index(drop=True)
    train_mask, eval_mask = np.asarray(train_mask, bool), np.asarray(eval_mask, bool)
    y, keep = make_target(d, target)
    tr_idx = np.flatnonzero(train_mask & keep)
    ev_all = np.flatnonzero(eval_mask)                    # predictions for every eval row ...
    ev_keep = keep[ev_all]                                # ... metrics on the labelled ones
    groups = d["family_id"].astype(str).to_numpy()
    clusters = d["examiner_key"].to_numpy()[ev_all][ev_keep]
    y_ev = y[ev_all][ev_keep].astype(int)
    todo = [r for r in (rungs or list(RUNGS)) if r in available_rungs(d, rows=train_mask)]
    fe_cols = _fe_columns(fixed_effects)
    fe_coverage = {}                      # share of labelled eval rows whose level is unseen/infrequent in training
    for c in fe_cols:
        counts = d[c].astype(str).iloc[tr_idx].value_counts()
        n_tr = d[c].astype(str).iloc[ev_all][ev_keep].map(counts).fillna(0)
        fe_coverage[c] = float((n_tr < MIN_LEVEL).mean()) if len(n_tr) else float("nan")
    preds, rows = {}, []

    if with_text:
        from src.models.text_baseline import choose_C, text_scores
        C = text_C
        if C is None:
            C, _ = choose_C(d["claim1_text"].iloc[tr_idx], y[tr_idx], groups[tr_idx], cv_folds=cv_folds)
        lab_or_eval = train_mask & keep | eval_mask
        s = np.full(len(d), np.nan)
        idx = np.flatnonzero(lab_or_eval)
        s[idx] = text_scores(d["claim1_text"].iloc[idx], np.nan_to_num(y[idx]), (train_mask & keep)[idx],
                             groups[idx], C=C, cv_folds=cv_folds)
        d[TEXT_COL] = s
        # R6-a: the bare text score (no controls). M6: R0 + text score + the same fixed effects as every rung,
        # so that "M6+M5 vs M6" isolates the measures and "M6 vs M0" isolates the text.
        preds["R6-a"] = s[ev_all]
        rows.append({"rung": "R6-a", "C": C, "features": TEXT_COL, "fixed_effects": ""})
        num0, cat0 = design_columns(d, "M0", fixed_effects=fixed_effects, rows=train_mask)
        num6 = num0 + [TEXT_COL]
        est, C6 = fit_rung(d, num6, cat0, y, tr_idx, groups, model=model, cv_folds=cv_folds, seed=seed)
        preds["M6"] = est.predict_proba(d[num6 + cat0].iloc[ev_all].astype({c: str for c in cat0}))[:, 1]
        rows.append({"rung": "M6", "C": C6, "features": ",".join(num6), "fixed_effects": ",".join(cat0)})

    for r in todo:
        num, cat = design_columns(d, r, fixed_effects=fixed_effects, rows=train_mask)
        est, C = fit_rung(d, num, cat, y, tr_idx, groups, model=model, cv_folds=cv_folds, seed=seed)
        preds[r] = est.predict_proba(d[num + cat].iloc[ev_all].astype({c: str for c in cat}))[:, 1]
        rows.append({"rung": r, "C": C, "features": ",".join(num), "fixed_effects": ",".join(cat)})
        if with_text and r == "M5":
            num2 = num + [TEXT_COL]
            est, C = fit_rung(d, num2, cat, y, tr_idx, groups, model=model, cv_folds=cv_folds, seed=seed)
            preds["M6+M5"] = est.predict_proba(d[num2 + cat].iloc[ev_all].astype({c: str for c in cat}))[:, 1]
            rows.append({"rung": "M6+M5", "C": C, "features": ",".join(num2), "fixed_effects": ",".join(cat)})

    metrics = []
    for row in rows:
        p = preds[row["rung"]][ev_keep]
        m = binary_metrics(y_ev, p)
        ci = metric_ci(y_ev, p, clusters, n_boot=n_boot, seed=seed)
        metrics.append({**row, **m, "auroc_ci_low": ci["ci_low"], "auroc_ci_high": ci["ci_high"],
                        "n_examiners": ci["n_clusters"]})
    comps = []
    for a, b, primary in [(a, b, True) for a, b in PRIMARY] + [(a, b, False) for a, b in SECONDARY]:
        if a in preds and b in preds:
            r = paired_delta(y_ev, preds[a][ev_keep], preds[b][ev_keep], clusters, n_boot=n_boot, seed=seed)
            comps.append({"comparison": f"{a} vs {b}", "primary": primary, **r})
    return {"metrics": pd.DataFrame(metrics), "comparisons": pd.DataFrame(comps), "predictions": preds,
            "fe_coverage": fe_coverage,
            "eval_index": ev_all, "eval_keep": ev_keep, "y_eval": y_ev, "clusters": clusters}


def results_by_subset(res: dict, subset_of_eval_rows, n_boot: int = 2000, seed: int = 0,
                      min_per_class: int = 5) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Metrics and comparisons of a run_ladder() result, pooled and per subset (e.g. IPC subclass) of the
    evaluation rows, from the SAME fitted models. `subset_of_eval_rows` is aligned with res['eval_index']."""
    sub = np.asarray(subset_of_eval_rows, dtype=object)[res["eval_keep"]]
    y, cl = res["y_eval"], res["clusters"]
    groups = [("pooled", np.ones(len(y), bool))] + [(str(s), sub == s) for s in sorted(set(sub))]
    mets, comps = [], []
    for name, m in groups:
        if min(int(y[m].sum()), int((1 - y[m]).sum())) < min_per_class:
            continue
        for rung, p in res["predictions"].items():
            pk = p[res["eval_keep"]][m]
            ci = metric_ci(y[m], pk, cl[m], n_boot=n_boot, seed=seed)
            mets.append({"subset": name, "rung": rung, **binary_metrics(y[m], pk),
                         "auroc_ci_low": ci["ci_low"], "auroc_ci_high": ci["ci_high"], "n_examiners": ci["n_clusters"]})
        for a, b, primary in [(a, b, True) for a, b in PRIMARY] + [(a, b, False) for a, b in SECONDARY]:
            if a in res["predictions"] and b in res["predictions"]:
                pa, pb = res["predictions"][a][res["eval_keep"]][m], res["predictions"][b][res["eval_keep"]][m]
                comps.append({"subset": name, "comparison": f"{a} vs {b}", "primary": primary,
                              **paired_delta(y[m], pa, pb, cl[m], n_boot=n_boot, seed=seed)})
    return pd.DataFrame(mets), pd.DataFrame(comps)
