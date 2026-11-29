"""Markdown validation report: snapshot summary, quality, expected values, correlations."""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import pandas as pd

from validation.build_snapshot import DEFAULT_SEED, load_seed
from validation.quality import missing_periods_detail, quality_summary
from validation.recompute import (
    expected_values,
    lagged_correlations,
    load_series,
    to_monthly,
    volatility_12m,
)

# Selic target vs IPCA 12m, Selic vs IPCA monthly, credit vs rate,
# NPL vs rate, FX vs IPCA 12m, Selic target vs credit.
CORRELATION_PAIRS: list[tuple[int, int]] = [
    (432, 13522), (1178, 433), (20539, 20714), (21082, 20714), (1, 13522), (432, 20539),
]
LAGS = (0, 3, 6, 12)
EXPECTED_COLS = [
    "ref_date", "value", "previous_value", "abs_change_1", "pct_change_1", "pct_change_12",
    "ma_3", "ma_6", "ma_12", "cumulative_12m", "ytd", "hist_max", "hist_min", "std_dev",
    "coef_variation", "zscore", "is_outlier_z", "is_outlier_iqr", "volatility_12m",
]
MAX_GAPS = 12

LIMITATIONS = """\
- Series nominais: os valores nao sao deflacionados; comparacoes no tempo ignoram inflacao.
- Correlacao nao implica causalidade; os coeficientes descrevem associacao linear entre series mensais.
- As janelas (medias moveis, 12 meses, volatilidade) sao posicionais sobre meses contiguos; meses sem dado permanecem vazios, sem preenchimento.
- Feriados nao sao tratados nas lacunas diarias: feriados nacionais aparecem como periodos ausentes e sao esperados.
- O z-score e sensivel a tendencia: series com tendencia forte geram z-scores altos sem que haja outlier real.
- `n/d` (NaN) significa sem comparacao: o valor nao e definido para aquela data (historico insuficiente, divisao por zero ou mes sem dado).
- Periodos incompletos: o mes corrente pode ter menos observacoes e alterar medias e somas mensais.
- Nao estacionariedade: series em nivel com tendencia (saldos, precos, taxas) podem exibir correlacao alta entre si sem relacao real (correlacao espuria); prefira comparar variacoes.
- Os valores esperados sao calculados no grao mensal: em series diarias, `value` e o ultimo valor do mes e `previous_value` e o ultimo valor do mes anterior, nao o dia util anterior.
- `ref_date` mostra entre parenteses o mes resolvido (ex.: `last (2026-09)`, `2024-12-31 (2024-12)`); uma data fixa sem dado no proprio mes resolve para o ultimo mes anterior com linha.
- `Level` (taxas anualizadas, razoes e indices ja acumulados): acumulado em 12 meses e no ano nao se aplicam (`n/d`); leia variacoes em pontos percentuais (`abs_change_1`); `pct_change_*` e uma variacao percentual de um percentual.
- `volatility_12m`: desvio padrao movel de 12 meses das variacoes mensais, em pontos percentuais (`abs_change`) para `Rate` e `Level` e em variacao percentual para `Stock` e `Flow`.
"""


def _fmt(v) -> str:
    if pd.api.types.is_bool(v):
        return str(bool(v))
    if v is None or pd.isna(v):
        return "n/d"
    return f"{float(v):.4f}"


def _table(header: list[str], rows: list[list]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join(["---"] * len(header)) + "|"]
    for r in rows:
        lines.append("| " + " | ".join("n/d" if x is None else str(x) for x in r) + " |")
    return lines


def _monthly(seed: pd.DataFrame, snapshot_dir: Path, code: int):
    match = seed[seed["CodigoSGS"] == code]
    path = Path(snapshot_dir) / f"sgs_{code}.csv"
    if match.empty:
        return None, "serie ausente do seed"
    if not path.exists():
        return None, "CSV ausente"
    df = load_series(path)
    if df.empty:
        return None, "CSV vazio"
    return to_monthly(df, match.iloc[0]["AggregationType"]), None


def _summary_section(snapshot_dir: Path) -> list[str]:
    path = Path(snapshot_dir) / "manifest.json"
    if not path.exists():
        return ["manifest.json nao encontrado no snapshot."]
    series = json.loads(path.read_text(encoding="utf-8")).get("series", {})
    rows = [[c, s["rows"], s.get("dropped_rows", 0), s.get("future_rows", 0),
             s["first_date"], s["last_date"]] for c, s in series.items()]
    return _table(["CodigoSGS", "rows", "dropped_rows", "future_rows", "first_date",
                   "last_date"], rows)


def _quality_section(seed, snapshot_dir, today) -> list[str]:
    q = quality_summary(seed, snapshot_dir, today)
    rows = [[_cell(v) for v in r] for r in q.itertuples(index=False)]
    lines = _table(list(q.columns), rows)
    gaps = missing_periods_detail(seed, snapshot_dir)
    daily = set(seed.loc[seed["Periodicity"] == "Daily", "CodigoSGS"].astype(int))
    notes = []
    for code, g in gaps.items():
        if g:
            more = " ..." if len(g) > MAX_GAPS else ""
            notes.append(f"- {code}: {len(g)} periodos ausentes: {', '.join(g[:MAX_GAPS])}{more}")
    if notes:
        lines += ["", "Lacunas detectadas:", ""] + notes
        if daily & {c for c, g in gaps.items() if g}:
            lines += ["", "Nota: em series diarias, feriados nacionais aparecem como lacunas e sao esperados."]
    return lines


def _cell(v):
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    return str(v)


def _ref_label(ref, period) -> str:
    """Render a ref date with the month it resolved to, e.g. "last (2026-09)"."""
    return f"{ref} ({period if isinstance(period, str) else 'n/d'})"


def _expected_section(seed, snapshot_dir, ref_dates) -> list[str]:
    lines: list[str] = []
    for r in seed.itertuples(index=False):
        m, why = _monthly(seed, snapshot_dir, int(r.CodigoSGS))
        lines += ["", f"### {r.CodigoSGS} - {r.Name} ({r.Unit}, {r.ChangeType})", ""]
        if m is None:
            lines.append(f"Sem valores esperados: {why}.")
            continue
        ev = expected_values(m, r.ChangeType, ref_dates)
        refs = [_ref_label(d, p) for d, p in zip(ev["ref_date"], ev["resolved_period"])]
        values = ev[EXPECTED_COLS[1:]].itertuples(index=False)
        lines += _table(EXPECTED_COLS, [[ref] + [_fmt(v) for v in row]
                                        for ref, row in zip(refs, values)])
    return lines


def _corr_section(seed, snapshot_dir, pairs) -> list[str]:
    header = ["par"] + [f"lag {k} r (n)" for k in LAGS]
    rows, skipped = [], []
    for a, b in pairs:
        ma, why_a = _monthly(seed, snapshot_dir, a)
        mb, why_b = _monthly(seed, snapshot_dir, b)
        if ma is None or mb is None:
            reason = [f"{c}: {w}" for c, w in ((a, why_a), (b, why_b)) if w]
            skipped.append(f"- {a} x {b}: {'; '.join(reason)}")
            rows.append([f"{a} x {b}"] + ["n/d"] * len(LAGS))
            continue
        res = lagged_correlations(ma, mb, LAGS)
        rows.append([f"{a} x {b}"] + [f"{_fmt(res[k][0])} ({res[k][1]})" for k in LAGS])
    lines = _table(header, rows)
    lines += ["", "Lag k correlaciona a primeira serie com a segunda defasada em k meses."]
    lines += ["", "Pares ignorados:", ""] + (skipped or ["- nenhum"])
    return lines


def _instability_section(seed, snapshot_dir) -> list[str]:
    """Per series, the years with the highest mean 12-month volatility (descriptive)."""
    rows = []
    for r in seed.itertuples():
        m, _ = _monthly(seed, snapshot_dir, int(r.CodigoSGS))
        if m is None:
            continue
        vol = volatility_12m(m, r.ChangeType).dropna()
        if vol.empty:
            rows.append([r.CodigoSGS, r.Name, "n/d", "n/d", "n/d"])
            continue
        by_year = vol.groupby(vol.index.year).mean().sort_values(ascending=False)
        top = by_year.head(3)
        rows.append([r.CodigoSGS, r.Name,
                     ", ".join(str(int(y)) for y in top.index),
                     _fmt(float(top.iloc[0])), r.ChangeType])
    lines = _table(["serie", "nome", "anos mais instaveis (top 3)",
                    "volatilidade media do 1o", "base"], rows)
    lines += ["", "Volatilidade = desvio padrao amostral em janela de 12 meses das variacoes "
              "mensais (p.p. para Rate/Level, percentual para Stock/Flow). Ranking dentro "
              "de cada serie; unidades diferentes nao sao comparaveis entre series."]
    return lines


def render_report(seed: pd.DataFrame, snapshot_dir: Path, ref_dates: list[str],
                  today: date, pairs: list[tuple[int, int]] | None = None) -> str:
    """Build the full Markdown report."""
    snapshot_dir = Path(snapshot_dir)
    pairs = CORRELATION_PAIRS if pairs is None else pairs
    out = ["# Relatorio de validacao - BACEN Financial Intelligence", "",
           f"Gerado em: {today.isoformat()}"]
    mpath = snapshot_dir / "manifest.json"
    if mpath.exists():
        m = json.loads(mpath.read_text(encoding="utf-8"))
        out += ["", f"Snapshot gerado em: {m.get('generated_at')}",
                f"Periodo do snapshot: {m.get('start')} a {m.get('end')}"]
    out += ["", "## Resumo do snapshot", ""] + _summary_section(snapshot_dir)
    out += ["", "## Qualidade por serie", ""] + _quality_section(seed, snapshot_dir, today)
    out += ["", "## Valores esperados"] + _expected_section(seed, snapshot_dir, ref_dates)
    out += ["", "## Correlacoes mensais", ""] + _corr_section(seed, snapshot_dir, pairs)
    out += ["", "## Instabilidade por ano", ""] + _instability_section(seed, snapshot_dir)
    out += ["", "## Limitacoes", "", LIMITATIONS.rstrip("\n")]
    return "\n".join(out) + "\n"


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--snapshot", type=Path, default=Path("data/snapshot"))
    p.add_argument("--out", type=Path, default=Path("validation/reports/validation_report.md"))
    p.add_argument("--ref", action="append", default=None)
    p.add_argument("--seed", type=Path, default=DEFAULT_SEED)
    p.add_argument("--today", type=date.fromisoformat, default=None)
    a = p.parse_args(argv)
    md = render_report(load_seed(a.seed), a.snapshot, a.ref or ["last"], a.today or date.today())
    a.out.parent.mkdir(parents=True, exist_ok=True)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(md)
    print(a.out)


if __name__ == "__main__":
    main()
