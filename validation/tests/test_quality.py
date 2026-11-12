from datetime import date, datetime

import pandas as pd
import pytest

from validation.quality import (
    duplicates,
    missing_periods,
    missing_periods_detail,
    quality_summary,
    staleness,
)

COLS = [
    "CodigoSGS", "Name", "Periodicity", "rows", "first_date", "last_date",
    "missing_periods", "duplicates", "days_since_last", "is_stale", "file_found",
]


def frame(dates, values=None):
    return pd.DataFrame(
        {"Data": pd.to_datetime(dates), "Valor": values or [1.0] * len(dates)}
    )


def test_monthly_missing_month():
    df = frame(["2024-01-01", "2024-02-01", "2024-04-01"])
    assert missing_periods(df, "Monthly") == ["2024-03"]


def test_monthly_any_day_of_month_has_no_gaps():
    df = frame(["2024-01-31", "2024-02-15", "2024-03-01"])
    assert missing_periods(df, "Monthly") == []


def test_daily_missing_friday_ignores_weekend():
    # Thu 2024-01-04, (Fri 05 missing), Mon 2024-01-08
    df = frame(["2024-01-04", "2024-01-08"])
    assert missing_periods(df, "Daily") == ["2024-01-05"]


def test_daily_no_gap_over_weekend():
    df = frame(["2024-01-05", "2024-01-08"])
    assert missing_periods(df, "Daily") == []


def test_empty_frame():
    assert missing_periods(frame([]), "Monthly") == []
    assert missing_periods(frame([]), "Daily") == []


def test_duplicates_counted():
    df = frame(["2024-01-01", "2024-01-01", "2024-01-01", "2024-02-01"])
    assert duplicates(df) == 2
    assert duplicates(frame(["2024-01-01"])) == 0


def test_staleness_monthly_uses_calendar_months():
    today = date(2026, 11, 12)
    assert staleness(date(2026, 9, 1), "Monthly", today) == (72, False)
    assert staleness(date(2026, 8, 1), "Monthly", today) == (103, True)
    assert staleness(date(2026, 11, 1), "Monthly", today) == (11, False)


def test_staleness_monthly_across_year_boundary():
    today = date(2027, 1, 5)
    assert staleness(date(2026, 11, 1), "Monthly", today)[1] is False
    assert staleness(date(2026, 10, 1), "Monthly", today)[1] is True


def test_staleness_unknown_periodicity_raises():
    with pytest.raises(ValueError):
        staleness(date(2024, 1, 1), "Weekly", date(2024, 2, 1))


def test_staleness_daily():
    today = date(2024, 6, 30)
    assert staleness(date(2024, 6, 23), "Daily", today) == (7, False)
    assert staleness(date(2024, 6, 22), "Daily", today) == (8, True)


def test_staleness_accepts_timestamp_and_datetime():
    today = date(2024, 6, 30)
    assert staleness(pd.Timestamp("2024-06-20"), "Daily", today) == (10, True)
    assert staleness(datetime(2024, 6, 29, 12), "Daily", today) == (1, False)


def make_seed():
    return pd.DataFrame(
        {
            "CodigoSGS": [1, 2, 3],
            "Name": ["A", "B", "C"],
            "Periodicity": ["Monthly", "Daily", "Monthly"],
        }
    )


def write(dirpath, code, rows):
    pd.DataFrame(rows, columns=["Data", "Valor"]).to_csv(
        dirpath / f"sgs_{code}.csv", index=False
    )


def test_quality_summary_and_detail(tmp_path):
    write(tmp_path, 1, [("2024-01-01", 1.0), ("2024-03-01", 2.0), ("2024-03-01", 2.0)])
    write(tmp_path, 2, [("2024-06-27", 1.0), ("2024-06-28", 1.0)])
    seed = make_seed()
    today = date(2024, 6, 30)
    out = quality_summary(seed, tmp_path, today)
    assert list(out.columns) == COLS
    assert list(out["CodigoSGS"]) == [1, 2, 3]
    a = out.iloc[0]
    assert (a["rows"], a["first_date"], a["last_date"]) == (3, "2024-01-01", "2024-03-01")
    assert (a["missing_periods"], a["duplicates"]) == (1, 1)
    assert a["days_since_last"] == 121 and bool(a["is_stale"]) and bool(a["file_found"])
    b = out.iloc[1]
    assert b["missing_periods"] == 0 and not b["is_stale"]
    c = out.iloc[2]
    assert c["rows"] == 0 and c["first_date"] is None and c["last_date"] is None
    assert c["missing_periods"] == 0 and c["duplicates"] == 0
    assert c["days_since_last"] is None and bool(c["is_stale"]) and not c["file_found"]
    assert missing_periods_detail(seed, tmp_path) == {1: ["2024-02"], 2: [], 3: []}
