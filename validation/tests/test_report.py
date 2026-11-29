import json
import subprocess
import sys
from datetime import date

import pandas as pd
import pytest

from validation import report
from validation.report import render_report

SECTIONS = [
    "## Resumo do snapshot",
    "## Qualidade por serie",
    "## Valores esperados",
    "## Correlacoes mensais",
    "## Instabilidade por ano",
    "## Limitacoes",
]


@pytest.fixture
def snap(tmp_path):
    months = pd.period_range("2023-01", "2024-12", freq="M")
    rate, stock, series = [], [], {}
    for i, p in enumerate(months):
        d = p.start_time.strftime("%Y-%m-%d")
        if str(p) == "2024-07":  # gap in the stock series
            stock.append(None)
        else:
            stock.append((d, 100.0 + i))
        rate.append((d, 1.0))
    stock = [x for x in stock if x]
    for code, rows in ((433, rate), (13522, stock)):
        df = pd.DataFrame(rows, columns=["Data", "Valor"])
        df.to_csv(tmp_path / f"sgs_{code}.csv", index=False, lineterminator="\n")
        series[str(code)] = {"rows": len(df), "dropped_rows": 0,
                             "first_date": df.Data.iloc[0], "last_date": df.Data.iloc[-1]}
    (tmp_path / "manifest.json").write_text(json.dumps({
        "generated_at": "2025-01-05T10:00:00Z", "start": "2023-01-01",
        "end": "2024-12-31", "series": series}), encoding="utf-8")
    return tmp_path


@pytest.fixture
def seed():
    return pd.DataFrame({
        "CodigoSGS": [433, 13522], "Name": ["IPCA monthly", "Stock proxy"],
        "NomePT": ["IPCA", "Estoque"], "Category": ["Prices", "Credit"],
        "Unit": ["%", "R$"], "Periodicity": ["Monthly", "Monthly"],
        "AggregationType": ["Last", "Last"], "ChangeType": ["Rate", "Stock"],
    })


def test_five_sections_in_order(snap, seed):
    md = render_report(seed, snap, ["2024-12-31", "last"], date(2025, 1, 10))
    h2 = [ln for ln in md.splitlines() if ln.startswith("## ")]
    assert h2 == SECTIONS
    assert md.startswith("# Relatorio de validacao - BACEN Financial Intelligence")
    assert "Gerado em: 2025-01-10" in md
    assert "Snapshot gerado em: 2025-01-05T10:00:00Z" in md


def test_quality_one_row_per_series_and_gap_line(snap, seed):
    md = render_report(seed, snap, ["last"], date(2025, 1, 10))
    q = md.split("## Qualidade por serie")[1].split("## Valores esperados")[0]
    rows = [ln for ln in q.splitlines() if ln.startswith("| 433 ") or ln.startswith("| 13522 ")]
    assert len(rows) == 2
    assert "- 13522: 1 periodos ausentes: 2024-07" in q


def test_expected_values_cumulative(snap, seed):
    md = render_report(seed, snap, ["2024-12-31"], date(2025, 1, 10))
    assert "### 433 - IPCA monthly (%, Rate)" in md
    assert "12.6825" in md
    assert "n/d" in md


def test_expected_values_render_resolved_period_and_all_columns(snap, seed):
    md = render_report(seed, snap, ["2024-12-31", "last", "2024-07-15", "1990-01-01"],
                       date(2025, 1, 10))
    sec = md.split("## Valores esperados")[1].split("## Correlacoes mensais")[0]
    header = next(ln for ln in sec.splitlines() if ln.startswith("| ref_date"))
    assert header == "| " + " | ".join(report.EXPECTED_COLS) + " |"
    for col in ("abs_change_1", "ma_6", "coef_variation", "is_outlier_iqr"):
        assert col in report.EXPECTED_COLS
    assert "| 2024-12-31 (2024-12) |" in sec
    assert "| last (2024-12) |" in sec
    # 13522 has no row for 2024-07 -> NaN month; 1990 precedes the series
    assert "| 2024-07-15 (2024-07) |" in sec
    assert "| 1990-01-01 (n/d) |" in sec


def test_daily_series_reports_resolved_month(tmp_path):
    days = pd.bdate_range("2024-09-02", "2024-10-15")
    df = pd.DataFrame({"Data": days.strftime("%Y-%m-%d"),
                       "Valor": [10.0 + i * 0.01 for i in range(len(days))]})
    df.to_csv(tmp_path / "sgs_1.csv", index=False, lineterminator="\n")
    seed = pd.DataFrame({
        "CodigoSGS": [1], "Name": ["FX daily"], "NomePT": ["Cambio"], "Category": ["FX"],
        "Unit": ["R$/US$"], "Periodicity": ["Daily"], "AggregationType": ["Last"],
        "ChangeType": ["Stock"],
    })
    md = render_report(seed, tmp_path, ["last", "2024-12-31"], date(2024, 10, 16), pairs=[])
    sec = md.split("## Valores esperados")[1].split("## Correlacoes mensais")[0]
    last_oct = f"{df['Valor'].iloc[-1]:.4f}"
    last_sep = f"{df.loc[df['Data'] <= '2024-09-30', 'Valor'].iloc[-1]:.4f}"
    for ref in ("last (2024-10)", "2024-12-31 (2024-10)"):
        row = next(ln for ln in sec.splitlines() if ln.startswith(f"| {ref} |"))
        cells = [c.strip() for c in row.strip("|").split("|")]
        assert cells[1:3] == [last_oct, last_sep]


def test_summary_shows_dropped_and_future_rows(snap, seed):
    m = json.loads((snap / "manifest.json").read_text(encoding="utf-8"))
    m["series"]["433"]["future_rows"] = 3
    (snap / "manifest.json").write_text(json.dumps(m), encoding="utf-8")
    md = render_report(seed, snap, ["last"], date(2025, 1, 10))
    summ = md.split("## Resumo do snapshot")[1].split("## Qualidade")[0]
    assert "| CodigoSGS | rows | dropped_rows | future_rows | first_date | last_date |" in summ
    assert "| 433 | 24 | 0 | 3 | 2023-01-01 | 2024-12-01 |" in summ
    # older manifest without future_rows falls back to 0
    assert "| 13522 | 23 | 0 | 0 |" in summ


def test_limitations_cover_non_stationarity_and_monthly_grain(snap, seed):
    md = render_report(seed, snap, ["last"], date(2025, 1, 10))
    lim = md.split("## Limitacoes")[1]
    assert "correlacao espuria" in lim
    assert "grao mensal" in lim and "previous_value" in lim


def test_correlations_and_skipped_pairs(snap, seed):
    md = render_report(seed, snap, ["last"], date(2025, 1, 10),
                       pairs=[(433, 13522), (432, 13522)])
    c = md.split("## Correlacoes mensais")[1].split("## Limitacoes")[0]
    assert "433 x 13522" in c
    assert "432 x 13522" in c and "n/d" in c
    assert "432" in c.split("Pares ignorados")[1]


def test_missing_manifest(snap, seed):
    (snap / "manifest.json").unlink()
    md = render_report(seed, snap, ["last"], date(2025, 1, 10))
    assert "manifest.json" in md.split("## Qualidade")[0]


def test_cli_writes_utf8_lf(snap, tmp_path, seed):
    seed_path = tmp_path / "seed.csv"
    seed.to_csv(seed_path, index=False)
    out = tmp_path / "sub" / "r.md"
    res = subprocess.run(
        [sys.executable, "-m", "validation.report", "--snapshot", str(snap),
         "--out", str(out), "--ref", "2024-12-31", "--ref", "last",
         "--seed", str(seed_path), "--today", "2025-01-10"],
        capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    assert str(out) in res.stdout
    raw = out.read_bytes()
    assert b"\r" not in raw
    raw.decode("utf-8")
    assert report.CORRELATION_PAIRS[0] == (432, 13522)


def test_instability_section_lists_years_or_nd(snap, seed):
    md = render_report(seed, snap, ["2024-12-31"], date(2025, 1, 10))
    body = md.split("## Instabilidade por ano")[1].split("## Limitacoes")[0]
    assert "anos mais instaveis" in body
    assert "n/d" in body or "20" in body
