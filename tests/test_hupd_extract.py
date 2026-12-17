"""Streaming extraction of selected HUPD JSON files from a year archive (tar.gz)."""
import io
import json
import shutil
import tarfile

import pandas as pd
import pytest

from src.data.hupd import extract_archive, KEEP_FIELDS


def _make_tar(path, docs, extra_members=()):
    with tarfile.open(path, "w:gz") as tf:
        for d in docs:
            raw = json.dumps(d).encode()
            ti = tarfile.TarInfo(f"2011/{d['application_number']}.json")
            ti.size = len(raw)
            tf.addfile(ti, io.BytesIO(raw))
        for name, raw in extra_members:
            ti = tarfile.TarInfo(name)
            ti.size = len(raw)
            tf.addfile(ti, io.BytesIO(raw))


def _doc(app, **kw):
    d = {"application_number": app, "publication_number": f"US2012{app[-7:]}A1-20120223", "title": "T " + app,
         "decision": "ACCEPTED", "main_ipcr_label": "A61B1734", "ipcr_labels": ["A61B1734", "A61B500"],
         "cpc_labels": [], "patent_number": "9114971", "filing_date": "20111110", "examiner_id": "92691.0",
         "examiner_name_last": "PANCHOLI", "examiner_name_first": "VISHAL", "examiner_name_middle": "",
         "inventor_list": [{"inventor_name_last": "Doe", "inventor_name_first": "J", "inventor_country": "DK"}],
         "abstract": "An abstract.", "claims": "1. A device comprising a part. 2. The device of claim 1.",
         "background": "B" * 50, "summary": "S", "full_description": "CROSS-REFERENCE ... 35 U.S.C. 371 " + "x" * 5000}
    d.update(kw)
    return d


@pytest.mark.parametrize("use_pigz", [
    False,
    pytest.param(True, marks=pytest.mark.skipif(shutil.which("pigz") is None,
                                                reason="pigz not installed (used only on the cluster)")),
])
def test_extract_selected_only(tmp_path, use_pigz):
    tar = tmp_path / "2011.tar.gz"
    _make_tar(tar, [_doc("13000001"), _doc("13000002"), _doc("13000003")],
              extra_members=[("2011/README.txt", b"hello"), ("2011/broken.json", b"{not json")])
    df = extract_archive(tar, {"13000001", "13000003", "99999999"}, use_pigz=use_pigz)
    assert sorted(df.app_id) == ["13000001", "13000003"]
    r = df.set_index("app_id").loc["13000001"]
    assert r.claims.startswith("1. A device")
    assert list(r.ipcr_labels) == ["A61B1734", "A61B500"]
    assert len(r.description_head) == 3000            # only the head of the description is kept
    assert json.loads(r.inventor_list)[0]["inventor_country"] == "DK"
    assert "full_description" not in df.columns and "background" not in df.columns
    assert set(KEEP_FIELDS) <= set(df.columns)


def test_missing_fields_become_null(tmp_path):
    tar = tmp_path / "2012.tar.gz"
    d = _doc("13000005")
    del d["examiner_id"], d["full_description"]
    _make_tar(tar, [d])
    df = extract_archive(tar, {"13000005"}, use_pigz=False)
    assert len(df) == 1 and pd.isna(df.examiner_id.iloc[0]) and df.description_head.iloc[0] in ("", None)


def test_empty_selection_returns_typed_empty_frame(tmp_path):
    tar = tmp_path / "2011.tar.gz"
    _make_tar(tar, [_doc("13000001")])
    df = extract_archive(tar, set(), use_pigz=False)
    assert len(df) == 0 and "app_id" in df.columns
