"""Population filter (PLAN §3.4): utility, original (continuation = 0), pre-AIA,
main IPC in the chosen subclasses, filed 2011-01-01 .. 2012-12-31."""
import pandas as pd

from src.data.population import select_population


def _meta():
    rows = [
        # app,      filed,        type,      cont, aia,     main IPC
        ("13000001", "2011-01-01", "Utility", 0, "false", "A61B1734"),   # keep (first day)
        ("13000002", "2012-12-31", "Utility", 0, "false", "H04W6400"),   # keep (last day)
        ("13000003", "2010-12-31", "Utility", 0, "false", "A61B1734"),   # too early
        ("13000004", "2013-01-01", "Utility", 0, "false", "A61B1734"),   # too late
        ("13000005", "2011-06-01", "Utility", 1, "false", "A61B1734"),   # continuation
        ("13000006", "2011-06-01", "Utility", 0, "true", "A61B1734"),    # AIA
        ("13000007", "2011-06-01", "Utility", 0, "Other", "A61B1734"),   # AIA status unknown
        ("13000008", "2011-06-01", "Design", 0, "false", "A61B1734"),    # not utility
        ("13000009", "2011-06-01", "Utility", 0, "false", "G06F1700"),   # other subclass
        ("13000010", "2011-06-01", "Utility", 0, "false", "A61B500"),    # keep
        ("13000010", "2011-06-01", "Utility", 0, "false", "A61B500"),    # duplicate row
    ]
    df = pd.DataFrame(rows, columns=["application_number", "filing_date", "application_invention_type",
                                     "continuation", "aia_first_to_file", "main_ipcr_label"])
    df["filing_date"] = pd.to_datetime(df.filing_date)
    df["examiner_full_name"] = "DOE, JANE"
    return df


def test_population_rows():
    pop, _ = select_population(_meta(), subclasses=("A61B", "H04W"))
    assert sorted(pop.app_id) == ["13000001", "13000002", "13000010"]
    assert pop.app_id.is_unique
    assert set(pop.ipc_main) == {"A61B", "H04W"}
    assert str(pop.filing_date.dtype).startswith("datetime64")


def test_yield_table_counts_each_step():
    _, y = select_population(_meta(), subclasses=("A61B", "H04W"))
    y = y.set_index("step").n
    assert y["all metadata rows"] == 11
    assert y["filed 2011-01-01..2012-12-31"] == 9
    assert y.iloc[-1] == 3
    assert list(y.values) == sorted(y.values, reverse=True)   # monotone


def test_patex_exclusions():
    from src.data.population import patex_exclusions
    pop = pd.DataFrame({"app_id": [f"1300000{i}" for i in range(1, 8)]})
    cont = pd.DataFrame({"application_number": ["13000001", "13000002", "13000003", "13000004", "13000005"],
                         "parent_application_number": ["61500001", "PCT/US2010/1", "11000001", "11000002", "11000003"],
                         "parent_filing_date": "2010-01-01",
                         "continuation_type": ["PRO", "NST", "CIP", "CON", "DIV"]})
    ad = pd.DataFrame({"application_number": ["13000001", "13000002", "13000003", "13000004", "13000005", "13000006"],
                       "aia_first_to_file": ["0", "0", "0", "0", "0", "1"],
                       "application_type": ["REGULAR"] * 6})
    kept, steps = patex_exclusions(pop, cont, ad)
    assert sorted(kept.app_id) == ["13000001", "13000002", "13000007"]    # 07: not in PatEx, kept
    s = dict(zip(steps.step, steps.n))
    assert s["not a continuation, CIP or divisional in PatEx"] == 4 and s["pre-AIA in PatEx"] == 3
    assert s["of which not found in PatEx application_data"] == 1
