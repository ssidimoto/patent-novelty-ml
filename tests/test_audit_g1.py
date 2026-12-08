"""Hand-audit helpers and Gate G1 (first action on the merits from PatEx transactions)."""
import numpy as np
import pandas as pd
import pytest

from src.data.audit import audit_sample, audit_agreement
from src.data.g1 import first_action_on_merits, faom_label


# ---------------- audit ----------------
def _labels(n=200):
    rng = np.random.default_rng(0)
    return pd.DataFrame({"app_id": [f"{i:08d}" for i in range(n)],
                         "split": rng.choice(["train", "val"], n, p=[0.8, 0.2]),
                         "y_core": rng.choice(["102", "103only", "noart"], n),
                         "ifw_number": [f"IFW{i}" for i in range(n)],
                         "first_ctnf_date": pd.Timestamp("2013-01-01")})


def test_audit_sample_is_train_only_balanced_and_reproducible():
    lab = _labels()
    sl = pd.DataFrame({"app_id": lab.app_id, "ipc_main": ["A61B", "H04W"] * 100})
    a = audit_sample(lab, sl, per_subclass=25, seed=1)
    b = audit_sample(lab, sl, per_subclass=25, seed=1)
    assert len(a) == 50 and a.ipc_main.value_counts().to_dict() == {"A61B": 25, "H04W": 25}
    assert set(a.app_id) <= set(lab[lab.split == "train"].app_id)
    assert list(a.app_id) == list(b.app_id)
    for c in ("audit_y_core", "audit_oa_found", "auditor", "audit_notes", "patent_center_url"):
        assert c in a.columns
    assert a.audit_y_core.isna().all()


def test_audit_agreement():
    df = pd.DataFrame({"y_core": ["102", "102", "103only", "noart", "103only", "102"],
                       "audit_y_core": ["102", "103only", "103only", "noart", None, "102"]})
    r = audit_agreement(df)
    assert r["n_audited"] == 5 and r["agreement"] == pytest.approx(0.8)
    assert 0 < r["kappa"] < 1


# ---------------- Gate G1 ----------------
def _tx():
    # PatEx 2022 transactions.csv header: application_number,event_code,recorded_date
    rows = [
        ("13000001", "CTRS", "2012-01-10"), ("13000001", "MCTRS", "2012-01-11"),     # restriction first
        ("13000001", "CTNF", "2012-05-01"), ("13000001", "MCTNF", "2012-05-02"),
        ("13000002", "N/=.", "2012-06-01"), ("13000002", "MN/=.", "2012-06-03"),     # first-action allowance
        ("13000003", "CTEQ", "2012-07-01"),                                          # Ex parte Quayle
        ("13000004", "CTFR", "2012-02-01"), ("13000004", "CTNF", "2012-08-01"),      # final before non-final
        ("13000005", "IDSC", "2012-01-01"),                                          # nothing on the merits yet
        ("13000006", "MFAIA", "2012-03-01"), ("13000006", "CTNF", "2012-09-01"),     # first-action interview
    ]
    return pd.DataFrame(rows, columns=["application_number", "event_code", "recorded_date"])


def test_first_action_on_merits_types():
    f = first_action_on_merits(_tx()).set_index("app_id")
    assert f.loc["13000001", "faom_type"] == "ctnf" and f.loc["13000001", "restriction_before_faom"]
    assert f.loc["13000001", "faom_date"] == pd.Timestamp("2012-05-01")
    assert f.loc["13000002", "faom_type"] == "allowance" and not f.loc["13000002", "restriction_before_faom"]
    assert f.loc["13000003", "faom_type"] == "quayle"
    assert f.loc["13000004", "faom_type"] == "ctfr"                       # true first action missing -> unusable
    assert f.loc["13000005", "faom_type"] == "none_yet"
    assert f.loc["13000006", "faom_type"] == "fai"


def test_faom_label_three_classes():
    f = first_action_on_merits(_tx())
    core = pd.DataFrame({"app_id": ["13000001", "13000006"], "y_core": ["103only", "102"],
                         "first_ctnf_date": pd.to_datetime(["2012-05-02", "2012-09-01"]), "c1_listed": [True, True]})
    y = faom_label(f, core, date_tolerance_days=7).set_index("app_id")
    assert y.loc["13000001", "y_faom3"] == "103only"                      # CTNF agrees with Lu's first CTNF date
    assert y.loc["13000002", "y_faom3"] == "none" and y.loc["13000003", "y_faom3"] == "none"
    assert pd.isna(y.loc["13000004", "y_faom3"]) and pd.isna(y.loc["13000005", "y_faom3"])
    assert pd.isna(y.loc["13000006", "y_faom3"])                          # FAI: excluded, flagged


def test_faom_label_requires_lu_date_agreement_and_examined_claim1():
    f = first_action_on_merits(_tx())
    core = pd.DataFrame({"app_id": ["13000001"], "y_core": ["noart"],
                         "first_ctnf_date": pd.to_datetime(["2012-07-30"]), "c1_listed": [True]})
    y = faom_label(f, core, date_tolerance_days=7).set_index("app_id")
    assert pd.isna(y.loc["13000001", "y_faom3"]) and y.loc["13000001", "g1_status"] == "ctnf_date_mismatch"
    core2 = core.assign(first_ctnf_date=pd.to_datetime(["2012-05-01"]))
    y2 = faom_label(f, core2).set_index("app_id")
    assert y2.loc["13000001", "y_faom3"] == "none"                        # examined claim 1, no art -> none
    core3 = core2.assign(c1_listed=[False])
    assert pd.isna(faom_label(f, core3).set_index("app_id").loc["13000001", "y_faom3"])   # claim 1 not examined


def test_allowance_after_restriction_is_excluded():
    """Claim 1 may have been withdrawn by the restriction: an allowance then says nothing about claim 1."""
    tx = pd.DataFrame([("13000010", "CTRS", "2012-01-10"), ("13000010", "N/=.", "2012-06-01")],
                      columns=["application_number", "event_code", "recorded_date"])
    y = faom_label(first_action_on_merits(tx), pd.DataFrame(columns=["app_id", "y_core", "first_ctnf_date",
                                                                     "c1_listed"])).set_index("app_id")
    assert pd.isna(y.loc["13000010", "y_faom3"]) and y.loc["13000010", "g1_status"] == "allowance_after_restriction"
