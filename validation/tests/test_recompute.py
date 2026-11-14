import math

import numpy as np
import pandas as pd
import pytest

from validation.recompute import (
    abs_change,
    cumulative_12m,
    expected_values,
    lagged_correlations,
    load_series,
    moving_average,
    outliers_iqr,
    outliers_z,
    pct_change,
    pearson,
    to_monthly,
    volatility_12m,
    ytd,
    zscore,
)


def monthly(values, start="2020-01"):
    idx = pd.period_range(start=start, periods=len(values), freq="M")
    return pd.Series(values, index=idx, name="Valor", dtype="float64")


def daily_df(dates, values):
    return pd.DataFrame({"Data": pd.to_datetime(dates), "Valor": values})


# --- load_series ---------------------------------------------------------

def test_load_series_types(tmp_path):
    p = tmp_path / "sgs_1.csv"
    p.write_text("Data,Valor\n2024-01-02,1.5\n2024-01-03,2\n", encoding="utf-8")
    df = load_series(p)
    assert list(df.columns) == ["Data", "Valor"]
    assert pd.api.types.is_datetime64_any_dtype(df["Data"])
    assert df["Valor"].dtype == "float64"
    assert df["Valor"].tolist() == [1.5, 2.0]


# --- to_monthly ----------------------------------------------------------

def test_to_monthly_last_picks_last_day_of_month():
    df = daily_df(["2024-01-02", "2024-01-31", "2024-01-15", "2024-02-10"], [1.0, 3.0, 2.0, 5.0])
    s = to_monthly(df, "Last")
    assert isinstance(s.index, pd.PeriodIndex)
    assert s.index.freqstr == "M"
    assert s.name == "Valor"
    assert s.loc[pd.Period("2024-01", "M")] == 3.0
    assert s.loc[pd.Period("2024-02", "M")] == 5.0


def test_to_monthly_average_and_sum():
    df = daily_df(["2024-01-01", "2024-01-02", "2024-02-01"], [1.0, 3.0, 4.0])
    assert to_monthly(df, "Average").tolist() == [2.0, 4.0]
    assert to_monthly(df, "Sum").tolist() == [4.0, 4.0]


@pytest.mark.parametrize("agg", ["Last", "Average", "Sum"])
def test_to_monthly_empty_month_is_nan_not_filled(agg):
    df = daily_df(["2024-01-10", "2024-03-10"], [1.0, 2.0])
    s = to_monthly(df, agg)
    assert len(s) == 3
    assert math.isnan(s.loc[pd.Period("2024-02", "M")])


def test_to_monthly_rejects_unknown_aggregation():
    with pytest.raises(ValueError):
        to_monthly(daily_df(["2024-01-01"], [1.0]), "Median")


# --- changes and moving averages ----------------------------------------

def test_pct_change_basic_and_zero_denominator_is_nan():
    s = monthly([100.0, 110.0, 0.0, 5.0, 0.0])
    r = pct_change(s, 1)
    assert math.isnan(r.iloc[0])
    assert r.iloc[1] == pytest.approx(10.0)
    assert r.iloc[2] == pytest.approx(-100.0)
    assert math.isnan(r.iloc[3])  # 5 / 0
    assert not np.isinf(r).any()


def test_pct_change_nan_denominator_is_nan():
    s = monthly([np.nan, 10.0, 20.0])
    r = pct_change(s, 1)
    assert math.isnan(r.iloc[1])
    assert r.iloc[2] == pytest.approx(100.0)


def test_abs_change():
    s = monthly([1.0, 4.0, 9.0])
    assert abs_change(s, 1).tolist()[1:] == [3.0, 5.0]
    assert abs_change(s, 2).iloc[2] == 8.0


def test_moving_average_window_3_first_two_nan():
    s = monthly([1.0, 2.0, 3.0, 4.0])
    ma = moving_average(s, 3)
    assert math.isnan(ma.iloc[0]) and math.isnan(ma.iloc[1])
    assert ma.iloc[2] == pytest.approx(2.0)
    assert ma.iloc[3] == pytest.approx(3.0)


# --- cumulative ----------------------------------------------------------

def test_cumulative_12m_rate_twelve_months_of_one_percent():
    s = monthly([1.0] * 12)
    assert round(cumulative_12m(s, "Rate").iloc[-1], 4) == 12.6825


def test_cumulative_12m_rate_eleven_observations_is_nan():
    s = monthly([1.0] * 11)
    assert cumulative_12m(s, "Rate").isna().all()


def test_cumulative_12m_rate_gap_in_window_is_nan():
    s = monthly([1.0] * 5 + [np.nan] + [1.0] * 6)
    assert math.isnan(cumulative_12m(s, "Rate").iloc[-1])


def test_cumulative_12m_flow_and_stock():
    s = monthly([float(i) for i in range(1, 14)])
    flow = cumulative_12m(s, "Flow")
    assert math.isnan(flow.iloc[10])
    assert flow.iloc[11] == 78.0
    assert flow.iloc[12] == 90.0
    stock = cumulative_12m(s, "Stock")
    assert stock.iloc[12] == pytest.approx((13 / 1 - 1) * 100)
    assert stock.iloc[:12].isna().all()


def test_cumulative_12m_rejects_unknown_type():
    with pytest.raises(ValueError):
        cumulative_12m(monthly([1.0] * 12), "Other")


def test_cumulative_12m_rate_negative_months_compound():
    s = monthly([-0.5] * 12)
    assert round(cumulative_12m(s, "Rate").iloc[-1], 4) == -5.8377
    assert round(ytd(monthly([-0.5] * 12, start="2024-01"), "Rate").iloc[-1], 4) == -5.8377


def test_level_cumulative_and_ytd_are_not_applicable():
    s = monthly([10.5, 10.75, 11.0] * 9, start="2022-01")
    c12, y = cumulative_12m(s, "Level"), ytd(s, "Level")
    assert c12.isna().all() and y.isna().all()
    assert c12.dtype == "float64" and c12.index.equals(s.index)
    assert y.dtype == "float64" and y.index.equals(s.index)


def test_expected_values_level_reads_change_in_points():
    s = monthly([10.5] * 12 + [11.25], start="2024-01")
    row = expected_values(s, "Level", ["last"]).iloc[0]
    assert row["abs_change_1"] == pytest.approx(0.75)
    assert row["pct_change_1"] == pytest.approx((11.25 / 10.5 - 1) * 100)
    assert math.isnan(row["cumulative_12m"]) and math.isnan(row["ytd"])


def test_ytd_rate_compounds_within_year_and_resets():
    s = monthly([1.0, 1.0, 2.0], start="2023-12")
    r = ytd(s, "Rate")
    assert r.iloc[0] == pytest.approx(1.0)  # Dec 2023 alone (single month in year)
    assert r.iloc[1] == pytest.approx(1.0)  # resets in Jan 2024
    assert r.iloc[2] == pytest.approx((1.01 * 1.02 - 1) * 100)


def test_ytd_flow_cumulative_sum_per_year():
    s = monthly([5.0, 1.0, 2.0, 3.0], start="2023-12")
    assert ytd(s, "Flow").tolist() == [5.0, 1.0, 3.0, 6.0]


def test_ytd_stock_vs_previous_december():
    s = monthly([90.0, 100.0, 105.0, 110.0], start="2023-11")
    r = ytd(s, "Stock")
    assert math.isnan(r.iloc[0]) and math.isnan(r.iloc[1])  # no Dec 2022
    assert r.iloc[2] == pytest.approx(5.0)
    assert r.iloc[3] == pytest.approx(10.0)


def test_ytd_rate_gap_propagates_nan_within_year_only():
    s = monthly([1.0, np.nan, 1.0, 1.0] + [1.0] * 8 + [2.0], start="2023-01")
    r = ytd(s, "Rate")
    assert r.iloc[0] == pytest.approx(1.0)
    assert r.iloc[1:12].isna().all()
    assert r.iloc[12] == pytest.approx(2.0)


# --- statistics ----------------------------------------------------------

def test_zscore_uses_sample_std():
    s = monthly([1.0, 2.0, 3.0, np.nan])
    z = zscore(s)
    assert z.iloc[0] == pytest.approx(-1.0)
    assert z.iloc[1] == pytest.approx(0.0)
    assert z.iloc[2] == pytest.approx(1.0)
    assert math.isnan(z.iloc[3])


def test_zscore_constant_series_is_nan():
    assert zscore(monthly([2.0, 2.0, 2.0])).isna().all()


def test_outliers_z_flags_only_injected_spike():
    rng = np.random.default_rng(42)
    values = rng.normal(10.0, 0.5, 60)
    values[30] = 30.0
    s = monthly(list(values))
    s.iloc[0] = np.nan
    flags = outliers_z(s)
    assert flags.dtype == bool
    assert flags.sum() == 1
    assert bool(flags.iloc[30])
    assert not bool(flags.iloc[0])


def test_outliers_iqr():
    s = monthly([1.0, 2.0, 3.0, 4.0, 5.0, 100.0, np.nan])
    flags = outliers_iqr(s)
    assert flags.dtype == bool
    assert flags.tolist() == [False, False, False, False, False, True, False]


def test_volatility_12m():
    s = monthly([100.0 * (1.01 ** i) for i in range(13)] + [200.0])
    v = volatility_12m(s)
    assert v.iloc[:12].isna().all()
    assert v.iloc[12] == pytest.approx(0.0, abs=1e-9)
    expected = pct_change(s, 1).iloc[2:14].std(ddof=1)
    assert v.iloc[13] == pytest.approx(expected)
    stock = volatility_12m(s, "Stock")
    assert stock.equals(v)


@pytest.mark.parametrize("change_type", ["Rate", "Level"])
def test_volatility_12m_rate_and_level_use_pp_changes(change_type):
    s = monthly([10.0 + i for i in range(13)] + [20.0])
    v = volatility_12m(s, change_type)
    assert v.iloc[:12].isna().all()
    assert v.iloc[12] == pytest.approx(0.0, abs=1e-9)
    expected = abs_change(s, 1).iloc[2:14].std(ddof=1)
    assert v.iloc[13] == pytest.approx(expected)


def test_volatility_12m_flow_uses_pct_changes():
    s = monthly([100.0 * (1.01 ** i) for i in range(13)] + [200.0])
    assert volatility_12m(s, "Flow").equals(volatility_12m(s, "Stock"))


def test_volatility_12m_rejects_unknown_type():
    with pytest.raises(ValueError):
        volatility_12m(monthly([1.0, 2.0]), "Price")


# --- correlation ---------------------------------------------------------

def test_pearson_with_itself():
    x = monthly([1.0, 3.0, 2.0, 5.0, 4.0])
    r, n = pearson(x, x)
    assert r == 1.0
    assert n == 5


def test_pearson_small_sample_is_nan():
    x = monthly([1.0, 2.0])
    r, n = pearson(x, x)
    assert math.isnan(r) and n == 2


def test_pearson_aligns_and_drops_nan_pairs():
    a = monthly([1.0, 2.0, np.nan, 4.0, 5.0])
    b = monthly([2.0, 4.0, 6.0, 8.0], start="2020-02")
    r, n = pearson(a, b)
    assert n == 3  # Feb, Apr, May
    assert r == pytest.approx(pearson(monthly([2.0, 4.0, 5.0]), monthly([2.0, 6.0, 8.0]))[0])


def test_pearson_constant_is_nan():
    r, n = pearson(monthly([1.0, 1.0, 1.0]), monthly([1.0, 2.0, 3.0]))
    assert math.isnan(r) and n == 3


def test_lagged_correlations_detects_lag_3():
    b = monthly([float(v) for v in np.sin(np.arange(40) * 0.7) * 10 + np.arange(40) % 5])
    a = b.shift(3)
    res = lagged_correlations(a, b)
    assert set(res) == {0, 3, 6, 12}
    r3, n3 = res[3]
    assert r3 == 1.0
    assert n3 == 37
    assert res[0][0] < 0.99


# --- expected_values -----------------------------------------------------

def test_expected_values_rows_and_columns():
    s = monthly([1.0] * 24 + [np.nan], start="2023-01")
    df = expected_values(s, "Rate", ["2024-12-31", "last", "2024-06-15", "1990-01-01"])
    assert list(df.columns) == [
        "ref_date", "resolved_period", "value", "previous_value", "abs_change_1", "pct_change_1", "pct_change_12",
        "ma_3", "ma_6", "ma_12", "cumulative_12m", "ytd", "hist_max", "hist_min", "std_dev",
        "coef_variation", "zscore", "is_outlier_z", "is_outlier_iqr", "volatility_12m",
    ]
    assert df["ref_date"].tolist() == ["2024-12-31", "last", "2024-06-15", "1990-01-01"]
    assert df["resolved_period"].tolist() == ["2024-12", "2024-12", "2024-06", None]
    dec = df.iloc[0]
    assert dec["value"] == 1.0
    assert round(dec["cumulative_12m"], 4) == 12.6825
    assert round(dec["ytd"], 4) == 12.6825
    assert dec["ma_12"] == pytest.approx(1.0)
    assert dec["std_dev"] == pytest.approx(0.0)
    # "last" resolves to the last non-NaN date (Dec 2024), not the trailing NaN
    assert df.iloc[1]["value"] == 1.0
    assert df.iloc[1]["cumulative_12m"] == pytest.approx(dec["cumulative_12m"])
    # mid-month date maps to that month
    assert df.iloc[2]["ytd"] == pytest.approx((1.01 ** 6 - 1) * 100)
    # date before the series: all NaN
    assert df.iloc[3].drop("ref_date").isna().all()


def test_expected_values_fixed_date_resolves_to_earlier_month_with_data():
    s = monthly([1.0, 2.0, 3.0], start="2024-01")
    df = expected_values(s, "Stock", ["2024-06-30", "last"])
    assert df["resolved_period"].tolist() == ["2024-03", "2024-03"]
    assert df["value"].tolist() == [3.0, 3.0]


def test_expected_values_history_is_up_to_ref_date():
    s = monthly([1.0, 5.0, 3.0, 100.0], start="2024-01")
    df = expected_values(s, "Stock", ["2024-03-01"])
    row = df.iloc[0]
    assert row["value"] == 3.0
    assert row["previous_value"] == 5.0
    assert row["abs_change_1"] == -2.0
    assert row["pct_change_1"] == pytest.approx(-40.0)
    assert row["hist_max"] == 5.0
    assert row["hist_min"] == 1.0
    assert row["std_dev"] == pytest.approx(2.0)
    assert row["coef_variation"] == pytest.approx(2.0 / 3.0 * 100)
    assert row["zscore"] == pytest.approx(0.0)
    assert row["ma_3"] == pytest.approx(3.0)
    assert math.isnan(row["ma_6"])
    assert math.isnan(row["pct_change_12"])
    assert row["is_outlier_z"] is False or row["is_outlier_z"] == False  # noqa: E712
