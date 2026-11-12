import json
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from validation.build_snapshot import build_snapshot, load_seed, write_series_csv
from validation.sgs_client import SGSError

SEED_PATH = "powerquery/seed/dim_indicador.csv"


def make_seed():
    return pd.DataFrame(
        {
            "CodigoSGS": [432, 433, 999],
            "Name": ["Selic", "IPCA", "Empty"],
            "Periodicity": ["Daily", "Monthly", "Monthly"],
            "SeriesStart": ["1999-03-05", "1980-01-01", "2010-05-01"],
        }
    )


def fake_fetcher(calls=None):
    def fetch(code, start, end, daily, **kwargs):
        if calls is not None:
            calls.append((code, start, end, daily))
        if code == 999:
            return pd.DataFrame({"Data": pd.to_datetime([]), "Valor": pd.Series([], dtype="float64")}), 0, 0
        df = pd.DataFrame(
            {"Data": pd.to_datetime(["2020-01-02", "2020-01-03"]), "Valor": [4.5, 4.25]}
        )
        return df, 1, 2

    return fetch


def test_load_seed_reads_real_seed():
    seed = load_seed(Path(SEED_PATH))
    assert {"CodigoSGS", "Periodicity", "SeriesStart"} <= set(seed.columns)
    assert len(seed) > 0


def test_write_series_csv_exact_bytes(tmp_path):
    df = pd.DataFrame({"Data": pd.to_datetime(["2020-01-02"]), "Valor": [4.5]})
    path = tmp_path / "x.csv"
    write_series_csv(df, path)
    raw = path.read_bytes().decode("utf-8")
    assert raw == "Data,Valor\n2020-01-02,4.5\n"
    assert "02/01/2020" not in raw and "4,5" not in raw


def test_build_snapshot_files_manifest_and_window(tmp_path):
    calls = []
    manifest = build_snapshot(
        make_seed(), tmp_path, date(2000, 1, 1), date(2026, 1, 1), fetcher=fake_fetcher(calls)
    )
    for code in (432, 433, 999):
        assert (tmp_path / f"sgs_{code}.csv").exists()
    assert (tmp_path / "sgs_999.csv").read_text(encoding="utf-8") == "Data,Valor\n"
    raw = (tmp_path / "manifest.json").read_bytes()
    assert b"\r" not in raw and raw.endswith(b"}\n")
    on_disk = json.loads(raw.decode("utf-8"))
    assert on_disk == manifest
    assert manifest["start"] == "2000-01-01" and manifest["end"] == "2026-01-01"
    assert manifest["generated_at"].endswith("Z") or "+" in manifest["generated_at"]
    assert list(manifest["series"]) == ["432", "433", "999"]
    assert manifest["series"]["432"] == {
        "rows": 2, "dropped_rows": 1, "future_rows": 2,
        "first_date": "2020-01-02", "last_date": "2020-01-03",
    }
    assert manifest["series"]["999"] == {
        "rows": 0, "dropped_rows": 0, "future_rows": 0, "first_date": None, "last_date": None,
    }
    starts = {c: (s, d) for c, s, _, d in calls}
    assert starts[432] == (date(2000, 1, 1), True)
    assert starts[999] == (date(2010, 5, 1), False)


def test_build_snapshot_sgs_error_raises_runtime_error(tmp_path):
    good = fake_fetcher()

    def fetch(code, start, end, daily, **kwargs):
        if code == 433:
            raise SGSError(code, 503, "http://x")
        return good(code, start, end, daily)

    with pytest.raises(RuntimeError) as exc:
        build_snapshot(make_seed(), tmp_path, date(2000, 1, 1), date(2026, 1, 1), fetcher=fetch)
    assert "433" in str(exc.value) and "503" in str(exc.value)
    assert (tmp_path / "sgs_432.csv").exists()
    assert not (tmp_path / "sgs_433.csv").exists()
    assert not (tmp_path / "manifest.json").exists()
