"""Independent pandas recomputation of the DAX measures (validation oracle).

All series functions take a monthly ``pd.Series`` (PeriodIndex, freq "M")
with one row per month; windows are positional, so gaps must stay as NaN
rows (``to_monthly`` guarantees that). NaN is never filled.
"""
from pathlib import Path

import numpy as np
import pandas as pd

# Rate: period variation in % (compounded). Level: annualised rates, ratios and
# already-accumulated indices (12m/YTD accumulation not applicable; read changes
# in percentage points via abs_change). Stock: balances and prices. Flow: summed.
CHANGE_TYPES = ("Rate", "Level", "Stock", "Flow")


def load_series(path: Path) -> pd.DataFrame:
    """Read a snapshot CSV (Data,Valor) with datetime and float dtypes."""
    df = pd.read_csv(path, encoding="utf-8")
    return pd.DataFrame(
        {"Data": pd.to_datetime(df["Data"]), "Valor": df["Valor"].astype("float64")}
    )


def to_monthly(df: pd.DataFrame, aggregation: str) -> pd.Series:
    """Aggregate observations to calendar months (empty months stay NaN)."""
    s = df.sort_values("Data").set_index("Data")["Valor"].astype("float64")
    r = s.resample("ME")
    if aggregation == "Last":
        out = r.last()
    elif aggregation == "Average":
        out = r.mean()
    elif aggregation == "Sum":
        out = r.sum(min_count=1)
    else:
        raise ValueError(f"unknown aggregation: {aggregation!r}")
    out.index = out.index.to_period("M")
    out.index.name = None
    return out.rename("Valor")


def _no_inf(s: pd.Series) -> pd.Series:
    return s.mask(np.isinf(s))


def pct_change(s: pd.Series, periods: int) -> pd.Series:
    """Percent change versus ``periods`` rows earlier; /0 and /NaN give NaN."""
    return _no_inf((s / s.shift(periods) - 1) * 100)


def abs_change(s: pd.Series, periods: int) -> pd.Series:
    """Absolute change versus ``periods`` rows earlier."""
    return s - s.shift(periods)


def moving_average(s: pd.Series, window: int) -> pd.Series:
    """Rolling mean, NaN until ``window`` non-NaN values are available."""
    return s.rolling(window, min_periods=window).mean()


def _check_type(change_type: str) -> None:
    if change_type not in CHANGE_TYPES:
        raise ValueError(f"unknown change type: {change_type!r}")


def _not_applicable(s: pd.Series) -> pd.Series:
    return pd.Series(np.nan, index=s.index, dtype="float64")


def cumulative_12m(s: pd.Series, change_type: str) -> pd.Series:
    """Trailing 12-month accumulation by change type; all NaN for Level."""
    _check_type(change_type)
    if change_type == "Level":
        return _not_applicable(s)
    if change_type == "Stock":
        return pct_change(s, 12)
    if change_type == "Flow":
        return s.rolling(12, min_periods=12).sum()
    logs = np.log1p(s / 100)
    return _no_inf(np.expm1(logs.rolling(12, min_periods=12).sum()) * 100)


def ytd(s: pd.Series, change_type: str) -> pd.Series:
    """Year-to-date accumulation; a NaN month makes the rest of its year NaN.

    All NaN for Level (accumulation not applicable).
    """
    _check_type(change_type)
    if change_type == "Level":
        return _not_applicable(s)
    years = s.index.year
    if change_type == "Stock":
        dec = s[s.index.month == 12]
        prev_dec = pd.Series(dec.to_numpy(), index=dec.index.year + 1)
        base = pd.Series(prev_dec.reindex(years).to_numpy(), index=s.index)
        return _no_inf((s / base - 1) * 100)
    gap = s.isna().astype("int64").groupby(years).cumsum() > 0
    if change_type == "Flow":
        out = s.groupby(years).cumsum()
    else:
        out = np.expm1(np.log1p(s / 100).groupby(years).cumsum()) * 100
    return _no_inf(out.mask(gap))


def zscore(s: pd.Series) -> pd.Series:
    """(s - mean) / sample std over all non-NaN values; std 0 gives NaN."""
    std = s.std(ddof=1)
    if not std or np.isnan(std):
        return pd.Series(np.nan, index=s.index, dtype="float64")
    return (s - s.mean()) / std


def outliers_z(s: pd.Series, threshold: float = 3.0) -> pd.Series:
    """True where |z| > threshold; NaN is False."""
    return (zscore(s).abs() > threshold).astype(bool)


def outliers_iqr(s: pd.Series, k: float = 1.5) -> pd.Series:
    """True outside [Q1 - k*IQR, Q3 + k*IQR] (linear quantiles); NaN is False."""
    q1, q3 = s.quantile(0.25), s.quantile(0.75)
    iqr = q3 - q1
    return ((s < q1 - k * iqr) | (s > q3 + k * iqr)).astype(bool)


def volatility_12m(s: pd.Series, change_type: str = "Stock") -> pd.Series:
    """Rolling 12-row sample std of the 1-period change.

    Rate and Level use the absolute change (percentage points); Stock and Flow
    use the percent change. NaN until 12 non-NaN changes are available.
    """
    _check_type(change_type)
    if change_type in ("Rate", "Level"):
        changes = abs_change(s, 1)
    else:
        changes = pct_change(s, 1)
    return changes.rolling(12, min_periods=12).std(ddof=1)


def pearson(a: pd.Series, b: pd.Series) -> tuple[float, int]:
    """Pearson r over aligned non-NaN pairs; (nan, n) if n < 3 or no variance."""
    pairs = pd.concat([a, b], axis=1, join="inner").dropna()
    n = len(pairs)
    if n < 3:
        return float("nan"), n
    x = pairs.iloc[:, 0].to_numpy(dtype="float64")
    y = pairs.iloc[:, 1].to_numpy(dtype="float64")
    dx, dy = x - x.mean(), y - y.mean()
    sxx, syy = float(np.dot(dx, dx)), float(np.dot(dy, dy))
    if sxx == 0 or syy == 0:
        return float("nan"), n
    r = float(np.dot(dx, dy)) / np.sqrt(sxx * syy)
    return float(np.clip(r, -1.0, 1.0)), n


def lagged_correlations(a: pd.Series, b: pd.Series, lags=(0, 3, 6, 12)) -> dict:
    """Map lag -> pearson(a, b lagged by ``lag`` periods)."""
    return {lag: pearson(a, b.shift(lag)) for lag in lags}


COLUMNS = [
    "ref_date", "resolved_period", "value", "previous_value", "abs_change_1", "pct_change_1", "pct_change_12",
    "ma_3", "ma_6", "ma_12", "cumulative_12m", "ytd", "hist_max", "hist_min", "std_dev",
    "coef_variation", "zscore", "is_outlier_z", "is_outlier_iqr", "volatility_12m",
]


def _position(s: pd.Series, ref: str) -> int:
    """Index position on or before ``ref`` (or last non-NaN); -1 if none."""
    if ref == "last":
        valid = np.flatnonzero(s.notna().to_numpy())
        return int(valid[-1]) if len(valid) else -1
    ts = pd.Timestamp(ref)
    idx = s.index
    key = pd.Period(ts, freq=idx.freq) if isinstance(idx, pd.PeriodIndex) else ts
    return int(idx.searchsorted(key, side="right")) - 1


def _period_label(idx, pos: int) -> str:
    key = idx[pos]
    return str(key) if isinstance(key, pd.Period) else pd.Timestamp(key).strftime("%Y-%m")


def expected_values(series: pd.Series, change_type: str, ref_dates: list) -> pd.DataFrame:
    """One row of expected measure values per reference date.

    ``ref_date`` is kept as given; ``resolved_period`` is the "YYYY-MM" month
    it resolved to (last non-NaN month for "last", the month on or before the
    date otherwise), or None when the date precedes the series.

    History-based stats (hist_max/min, std_dev, coef_variation, zscore and
    both outlier flags) use the series up to and including the ref date.
    """
    _check_type(change_type)
    s = series.sort_index().astype("float64")
    full = {
        "abs_change_1": abs_change(s, 1),
        "pct_change_1": pct_change(s, 1),
        "pct_change_12": pct_change(s, 12),
        "ma_3": moving_average(s, 3),
        "ma_6": moving_average(s, 6),
        "ma_12": moving_average(s, 12),
        "cumulative_12m": cumulative_12m(s, change_type),
        "ytd": ytd(s, change_type),
        "volatility_12m": volatility_12m(s, change_type),
    }
    rows = []
    for ref in ref_dates:
        row = {c: np.nan for c in COLUMNS}
        row["ref_date"] = ref
        row["resolved_period"] = None
        pos = _position(s, ref)
        if pos >= 0:
            row["resolved_period"] = _period_label(s.index, pos)
            hist = s.iloc[: pos + 1]
            mean, std = hist.mean(), hist.std(ddof=1)
            row.update({k: v.iloc[pos] for k, v in full.items()})
            row["value"] = s.iloc[pos]
            row["previous_value"] = s.iloc[pos - 1] if pos > 0 else np.nan
            row["hist_max"], row["hist_min"] = hist.max(), hist.min()
            row["std_dev"] = std
            row["coef_variation"] = std / mean * 100 if mean else np.nan
            row["zscore"] = zscore(hist).iloc[-1]
            row["is_outlier_z"] = bool(outliers_z(hist).iloc[-1])
            row["is_outlier_iqr"] = bool(outliers_iqr(hist).iloc[-1])
        rows.append(row)
    out = pd.DataFrame(rows, columns=COLUMNS)
    # keep None (not NaN) for unresolved dates under pandas' string inference
    out["resolved_period"] = pd.Series(
        [r["resolved_period"] for r in rows], index=out.index, dtype="object"
    )
    return out
