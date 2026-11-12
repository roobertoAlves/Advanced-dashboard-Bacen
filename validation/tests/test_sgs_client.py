from datetime import date

import pandas as pd
import pytest
import requests

from validation.sgs_client import (
    SGSError,
    build_url,
    fetch_series,
    parse_response,
    split_windows,
)


class FakeResponse:
    def __init__(self, status_code, payload=None, invalid_json=False):
        self.status_code = status_code
        self._payload = payload if payload is not None else []
        self._invalid_json = invalid_json

    def json(self):
        if self._invalid_json:
            raise requests.JSONDecodeError("Expecting value", "<html>", 0)
        return self._payload


class FakeSession:
    """Returns programmed responses in order; an Exception item is raised."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, timeout):
        self.calls.append((url, timeout))
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def rows(*pairs):
    return [{"data": d, "valor": v} for d, v in pairs]


def test_build_url_formats_dates():
    assert build_url(432, date(2000, 1, 1), date(2000, 12, 31)) == (
        "https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados"
        "?formato=json&dataInicial=01/01/2000&dataFinal=31/12/2000"
    )


def test_split_windows_ten_years_no_overlap():
    w = split_windows(date(2000, 1, 1), date(2025, 6, 30))
    assert w == [
        (date(2000, 1, 1), date(2009, 12, 31)),
        (date(2010, 1, 1), date(2019, 12, 31)),
        (date(2020, 1, 1), date(2025, 6, 30)),
    ]


def test_split_windows_short_range_single_window():
    assert split_windows(date(2020, 3, 1), date(2021, 1, 1)) == [
        (date(2020, 3, 1), date(2021, 1, 1))
    ]


def test_split_windows_end_on_window_boundary_has_no_empty_tail():
    assert split_windows(date(2000, 1, 1), date(2009, 12, 31)) == [
        (date(2000, 1, 1), date(2009, 12, 31))
    ]


def test_split_windows_leap_day_start():
    w = split_windows(date(2000, 2, 29), date(2015, 1, 1))
    assert w[0] == (date(2000, 2, 29), date(2010, 2, 28))
    assert w[1] == (date(2010, 3, 1), date(2015, 1, 1))


def test_parse_response_drops_blank_and_dedups():
    df, dropped, future = parse_response(
        rows(
            ("01/01/2020", "4.5"),
            ("02/01/2020", ""),
            ("03/01/2020", "-"),
            ("01/01/2020", "4.75"),
        )
    )
    assert (dropped, future) == (2, 0)
    assert len(df) == 1 and df.loc[0, "Valor"] == 4.75


def test_parse_response_types_and_order():
    df, dropped, future = parse_response(
        rows(("02/01/2020", "12.25"), ("01/01/2020", "1"))
    )
    assert (dropped, future) == (0, 0)
    assert list(df.columns) == ["Data", "Valor"]
    assert pd.api.types.is_datetime64_any_dtype(df["Data"])
    assert df["Valor"].dtype == "float64"
    assert list(df["Data"]) == [pd.Timestamp("2020-01-01"), pd.Timestamp("2020-01-02")]
    assert list(df.index) == [0, 1]


def test_parse_response_counts_rows_after_end_separately():
    df, dropped, future = parse_response(
        rows(("31/12/2020", "1"), ("01/01/2021", "2"), ("01/02/2021", "3"), ("02/02/2021", "")),
        end=date(2020, 12, 31),
    )
    assert (dropped, future) == (1, 2)
    assert list(df["Data"]) == [pd.Timestamp("2020-12-31")]


def test_parse_response_empty_payload():
    df, dropped, future = parse_response([])
    assert dropped == 0 and future == 0 and df.empty
    assert list(df.columns) == ["Data", "Valor"]
    assert df["Valor"].dtype == "float64"


def test_fetch_series_two_daily_windows_dedup_boundary():
    session = FakeSession(
        [
            FakeResponse(200, rows(("01/01/2000", "1"), ("31/12/2009", "2"))),
            FakeResponse(200, rows(("31/12/2009", "2.5"), ("01/01/2010", "3"))),
        ]
    )
    df, dropped, future = fetch_series(
        11, date(2000, 1, 1), date(2010, 6, 30), daily=True, session=session
    )
    assert len(session.calls) == 2
    assert "dataInicial=01/01/2000&dataFinal=31/12/2009" in session.calls[0][0]
    assert "dataInicial=01/01/2010&dataFinal=30/06/2010" in session.calls[1][0]
    assert session.calls[0][1] == 30
    assert list(df["Data"]) == [
        pd.Timestamp("2000-01-01"),
        pd.Timestamp("2009-12-31"),
        pd.Timestamp("2010-01-01"),
    ]
    assert list(df["Valor"]) == [1.0, 2.5, 3.0]
    assert (dropped, future) == (0, 0)


def test_fetch_series_sums_invalid_and_future_separately():
    session = FakeSession(
        [
            FakeResponse(200, rows(("01/01/2000", ""), ("02/01/2000", "1"))),
            FakeResponse(
                200, rows(("01/01/2010", "2"), ("01/07/2010", "9"), ("02/07/2010", "-"))
            ),
        ]
    )
    df, dropped, future = fetch_series(
        11, date(2000, 1, 1), date(2010, 6, 30), daily=True, session=session
    )
    assert (dropped, future) == (2, 1)
    assert list(df["Valor"]) == [1.0, 2.0]


def test_fetch_series_non_daily_uses_single_request():
    session = FakeSession([FakeResponse(200, rows(("01/01/2000", "1")))])
    fetch_series(432, date(2000, 1, 1), date(2025, 1, 1), daily=False, session=session)
    assert len(session.calls) == 1


def test_fetch_series_500_every_attempt_raises_after_backoff():
    session = FakeSession([FakeResponse(500) for _ in range(4)])
    sleeps = []
    with pytest.raises(SGSError) as exc:
        fetch_series(
            432, date(2020, 1, 1), date(2020, 12, 31), daily=False,
            session=session, sleep=sleeps.append,
        )
    assert exc.value.code == 432
    assert exc.value.status == 500
    assert exc.value.url == build_url(432, date(2020, 1, 1), date(2020, 12, 31))
    assert len(session.calls) == 4
    assert sleeps == [1, 2, 4]


def test_fetch_series_500_then_200_returns_data():
    session = FakeSession([FakeResponse(500), FakeResponse(200, rows(("01/01/2020", "5")))])
    sleeps = []
    df, dropped, _ = fetch_series(
        432, date(2020, 1, 1), date(2020, 12, 31), daily=False,
        session=session, sleep=sleeps.append,
    )
    assert len(df) == 1 and dropped == 0
    assert sleeps == [1]


def test_fetch_series_4xx_fails_without_retry():
    session = FakeSession([FakeResponse(406), FakeResponse(200)])
    sleeps = []
    with pytest.raises(SGSError) as exc:
        fetch_series(
            11, date(2000, 1, 1), date(2020, 12, 31), daily=False,
            session=session, sleep=sleeps.append,
        )
    assert exc.value.status == 406
    assert len(session.calls) == 1
    assert sleeps == []


def test_fetch_series_retries_on_request_exception():
    session = FakeSession(
        [requests.ConnectionError("boom"), FakeResponse(200, rows(("01/01/2020", "5")))]
    )
    sleeps = []
    df, _, _ = fetch_series(
        432, date(2020, 1, 1), date(2020, 12, 31), daily=False,
        session=session, sleep=sleeps.append,
    )
    assert len(df) == 1
    assert sleeps == [1]


def test_fetch_series_request_exception_every_attempt_raises():
    session = FakeSession([requests.Timeout("t") for _ in range(4)])
    with pytest.raises(SGSError) as exc:
        fetch_series(
            432, date(2020, 1, 1), date(2020, 12, 31), daily=False,
            session=session, sleep=lambda s: None,
        )
    assert exc.value.status is None
    assert exc.value.code == 432


def test_fetch_series_404_is_empty_window_and_continues():
    session = FakeSession(
        [FakeResponse(404), FakeResponse(200, rows(("01/01/2010", "3")))]
    )
    sleeps = []
    df, dropped, _ = fetch_series(
        432, date(2000, 1, 1), date(2010, 6, 30), daily=True,
        session=session, sleep=sleeps.append,
    )
    assert len(session.calls) == 2
    assert sleeps == []
    assert dropped == 0
    assert list(df["Data"]) == [pd.Timestamp("2010-01-01")]
    assert list(df["Valor"]) == [3.0]


def test_fetch_series_404_only_returns_empty_frame():
    df, dropped, future = fetch_series(
        432, date(1990, 1, 1), date(1990, 12, 31), daily=False,
        session=FakeSession([FakeResponse(404)]),
    )
    assert df.empty and dropped == 0 and future == 0
    assert list(df.columns) == ["Data", "Valor"]


def test_fetch_series_400_still_raises_without_retry():
    session = FakeSession([FakeResponse(400), FakeResponse(200)])
    with pytest.raises(SGSError) as exc:
        fetch_series(
            432, date(2020, 1, 1), date(2020, 12, 31), daily=False,
            session=session, sleep=lambda s: None,
        )
    assert exc.value.status == 400
    assert len(session.calls) == 1


def test_fetch_series_invalid_json_is_retried():
    session = FakeSession(
        [FakeResponse(200, invalid_json=True), FakeResponse(200, rows(("01/01/2020", "5")))]
    )
    sleeps = []
    df, dropped, _ = fetch_series(
        432, date(2020, 1, 1), date(2020, 12, 31), daily=False,
        session=session, sleep=sleeps.append,
    )
    assert list(df["Valor"]) == [5.0] and dropped == 0
    assert len(session.calls) == 2
    assert sleeps == [1]


def test_fetch_series_invalid_json_every_attempt_raises_with_status():
    session = FakeSession([FakeResponse(200, invalid_json=True) for _ in range(4)])
    sleeps = []
    with pytest.raises(SGSError) as exc:
        fetch_series(
            432, date(2020, 1, 1), date(2020, 12, 31), daily=False,
            session=session, sleep=sleeps.append,
        )
    assert exc.value.status == 200
    assert exc.value.code == 432
    assert exc.value.url == build_url(432, date(2020, 1, 1), date(2020, 12, 31))
    assert len(session.calls) == 4
    assert sleeps == [1, 2, 4]
