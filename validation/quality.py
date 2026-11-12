"""Data quality checks for the SGS snapshot series."""
from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import pandas as pd

from validation.recompute import load_series

STALE_DAYS_DAILY = 7
STALE_MONTHS_MONTHLY = 2


def missing_periods(df: pd.DataFrame, periodicity: str) -> list[str]:
    """List periods absent between the first and last observation.

    Monthly: missing "YYYY-MM" months. Daily: missing Mon-Fri dates as
    "YYYY-MM-DD". Brazilian holidays are NOT treated, so they appear as
    gaps; the report labels them as expected.
    """
    if df.empty:
        return []
    dates = pd.to_datetime(df["Data"])
    if periodicity == "Monthly":
        have = set(dates.dt.to_period("M"))
        full = pd.period_range(min(have), max(have), freq="M")
        return [str(p) for p in full if p not in have]
    have_days = set(dates.dt.normalize())
    full = pd.bdate_range(min(have_days), max(have_days))
    return [d.strftime("%Y-%m-%d") for d in full if d not in have_days]


def duplicates(df: pd.DataFrame) -> int:
    """Number of rows beyond the first for each duplicated Data."""
    return int(df["Data"].duplicated().sum())


def staleness(last_date, periodicity: str, today: date) -> tuple[int, bool]:
    """Days since the last observation and whether the series is stale.

    Daily: stale when more than 7 calendar days old. Monthly: stale when the
    last observation's month is more than 2 calendar months behind today's
    month (SGS dates monthly data on day 1 and publishes with a lag). The day
    count is always returned for information.
    """
    if isinstance(last_date, datetime):  # includes pd.Timestamp
        last_date = last_date.date()
    days = (today - last_date).days
    if periodicity == "Monthly":
        months = (today.year * 12 + today.month) - (last_date.year * 12 + last_date.month)
        return days, months > STALE_MONTHS_MONTHLY
    if periodicity == "Daily":
        return days, days > STALE_DAYS_DAILY
    raise ValueError(f"unknown periodicity: {periodicity!r}")


def _load(snapshot_dir: Path, code) -> pd.DataFrame | None:
    path = Path(snapshot_dir) / f"sgs_{code}.csv"
    return load_series(path) if path.exists() else None


def quality_summary(seed: pd.DataFrame, snapshot_dir: Path, today: date) -> pd.DataFrame:
    """One quality row per seed series, in seed order."""
    rows = []
    for r in seed.itertuples(index=False):
        df = _load(snapshot_dir, r.CodigoSGS)
        base = {"CodigoSGS": r.CodigoSGS, "Name": r.Name, "Periodicity": r.Periodicity}
        if df is None or df.empty:
            rows.append({**base, "rows": 0, "first_date": None, "last_date": None,
                         "missing_periods": 0, "duplicates": 0,
                         "days_since_last": None, "is_stale": True,
                         "file_found": df is not None})
            continue
        last = df["Data"].max()
        days, stale = staleness(last, r.Periodicity, today)
        rows.append({**base, "rows": len(df),
                     "first_date": df["Data"].min().strftime("%Y-%m-%d"),
                     "last_date": last.strftime("%Y-%m-%d"),
                     "missing_periods": len(missing_periods(df, r.Periodicity)),
                     "duplicates": duplicates(df), "days_since_last": days,
                     "is_stale": stale, "file_found": True})
    cols = ["CodigoSGS", "Name", "Periodicity", "rows", "first_date", "last_date",
            "missing_periods", "duplicates", "days_since_last", "is_stale", "file_found"]
    out = pd.DataFrame(rows, columns=cols)
    for c in ("first_date", "last_date", "days_since_last"):
        out[c] = pd.Series([r[c] for r in rows], index=out.index, dtype="object")
    return out


def missing_periods_detail(seed: pd.DataFrame, snapshot_dir: Path) -> dict[int, list[str]]:
    """Actual gaps per CodigoSGS (empty list when the file is missing)."""
    out: dict[int, list[str]] = {}
    for r in seed.itertuples(index=False):
        df = _load(snapshot_dir, r.CodigoSGS)
        out[int(r.CodigoSGS)] = [] if df is None else missing_periods(df, r.Periodicity)
    return out
