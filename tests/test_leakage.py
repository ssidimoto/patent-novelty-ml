import numpy as np
"""Leakage checks (TEAM_WORKPLAN P1 task 6) on toy data: each check must catch its leak."""
import pandas as pd
import pytest

from src.eval.leakage import (LeakageError, check_family_split, check_label_lock, check_no_outcome_columns,
                              check_as_of, check_feature_keys)


def _slice():
    return pd.DataFrame({"app_id": ["1", "2", "3", "4"], "family_id": ["A", "A", "B", "C"],
                         "split": ["train", "train", "val", "test"],
                         "filing_date": pd.to_datetime(["2011-03-01", "2011-04-01", "2012-05-01", "2012-08-01"]),
                         "first_ctnf_date": pd.to_datetime(["2012-09-01", "2012-10-01", "2013-05-01", "2013-08-01"])})


def test_family_split_ok_and_leak():
    check_family_split(_slice())
    bad = _slice().assign(family_id=["A", "A", "A", "C"])
    with pytest.raises(LeakageError, match="family"):
        check_family_split(bad)


def test_label_lock():
    lab = pd.DataFrame({"app_id": ["1", "2", "3"]})
    check_label_lock(lab, _slice())
    with pytest.raises(LeakageError, match="test"):
        check_label_lock(pd.DataFrame({"app_id": ["1", "4"]}), _slice())


def test_outcome_columns_are_caught():
    eval_cols = {"app_id", "mail_dt", "form892", "rej102"}
    label_cols = {"app_id", "y_core", "granted"}
    ok = pd.DataFrame({"app_id": ["1"], "maxsim": [0.3], "exam_loo_102": [0.4]})
    check_no_outcome_columns(ok, eval_cols, label_cols)
    for bad_col in ("mail_dt", "y_core", "granted", "oa_flag_any", "c1_listed", "citation_in_oa"):
        with pytest.raises(LeakageError, match=bad_col):
            check_no_outcome_columns(ok.assign(**{bad_col: [1]}), eval_cols, label_cols)


def test_as_of_with_retrieved_documents():
    corpus = pd.DataFrame({"doc_id": ["d_old", "d_new"], "pub_date": pd.to_datetime(["2010-01-01", "2011-03-15"])})
    feats = pd.DataFrame({"app_id": ["1", "2"], "best_doc_id": ["d_old", "d_old"],
                          "best_pair_ids": [["d_old", "d_old"], ["d_old", "d_old"]]})
    check_as_of(feats, _slice(), corpus)
    leak = feats.assign(best_doc_id=["d_new", "d_old"])                 # published after app 1 was filed
    with pytest.raises(LeakageError, match="best_doc_id"):
        check_as_of(leak, _slice(), corpus)
    leak2 = feats.assign(best_pair_ids=[["d_old", "d_new"], ["d_old", "d_old"]])
    with pytest.raises(LeakageError, match="best_pair_ids"):
        check_as_of(leak2, _slice(), corpus)


def test_as_of_provenance_columns_and_examiner_rule():
    feats = pd.DataFrame({"app_id": ["1"], "fleming_max_input_date": pd.to_datetime(["2011-02-01"]),
                          "exam_loo_max_input_date": pd.to_datetime(["2012-08-01"])})
    check_as_of(feats, _slice())                                         # exam_*: before first CTNF is fine
    with pytest.raises(LeakageError, match="fleming_max_input_date"):
        check_as_of(feats.assign(fleming_max_input_date=pd.to_datetime(["2011-03-01"])), _slice())  # == filing date
    with pytest.raises(LeakageError, match="exam_loo_max_input_date"):
        check_as_of(feats.assign(exam_loo_max_input_date=pd.to_datetime(["2012-09-01"])), _slice())


def test_as_of_reports_unverifiable_files():
    r = check_as_of(pd.DataFrame({"app_id": ["1"], "atypicality": [0.2]}), _slice())
    assert r["verified_columns"] == [] and r["unverified"] is True


def test_feature_keys():
    check_feature_keys(pd.DataFrame({"app_id": ["1", "2"]}), _slice())
    with pytest.raises(LeakageError, match="duplicate"):
        check_feature_keys(pd.DataFrame({"app_id": ["1", "1"]}), _slice())
    with pytest.raises(LeakageError, match="not in the slice"):
        check_feature_keys(pd.DataFrame({"app_id": ["1", "99"]}), _slice())


def test_examiner_features_need_provenance():
    from src.eval.leakage import check_as_of
    f = pd.DataFrame({"app_id": ["1"], "exam_loo_102": [0.4]})
    with pytest.raises(LeakageError, match="provenance"):
        check_as_of(f, _slice())
    ok = f.assign(exam_loo_max_input_date=pd.to_datetime(["2011-06-01"]))
    assert "exam_loo_max_input_date" in check_as_of(ok, _slice())["verified_columns"]


def test_eval_only_lock_scans_every_file(tmp_path):
    from src.eval.leakage import check_eval_only_lock
    sl = pd.DataFrame({"app_id": ["1", "2"], "split": ["train", "test"]})
    pd.DataFrame({"app_id": ["1"], "x": [1]}).to_parquet(tmp_path / "oa_rows.parquet")
    pd.DataFrame({"doc": ["d"]}).to_parquet(tmp_path / "no_app_id.parquet")
    check_eval_only_lock(tmp_path, sl)
    pd.DataFrame({"app_id": ["1", "2"], "rej102": [1, 0]}).to_parquet(tmp_path / "examiner_history.parquet")
    with pytest.raises(LeakageError, match="examiner_history"):
        check_eval_only_lock(tmp_path, sl)


def test_missingness_by_class_flags_label_driven_missing_values():
    from src.eval.leakage import missingness_by_class
    df = pd.DataFrame({"fe": ["a", "NA", "NA", "b"], "x": [1.0, None, 2.0, 3.0], "ok": [1.0, 2.0, 3.0, 4.0]})
    g = missingness_by_class(df, ["fe", "x", "ok"], np.array([1, 0, 0, 1])).set_index("column")
    assert g.loc["fe", "gap"] == 1.0 and g.loc["x", "gap"] == 0.5 and g.loc["ok", "gap"] == 0.0
