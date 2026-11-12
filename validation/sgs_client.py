"""Client for the BACEN SGS open-data API (date-range queries only).

API fact: a window with no data returns HTTP 404 (body "Value(s) not found"),
which is treated as an empty window, not an error. Other 4xx fail immediately.
"""
import time
from datetime import date, timedelta

import pandas as pd
import requests

BASE_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados"
TIMEOUT = 30


class SGSError(Exception):
    """Request failed after retries (status is None for network errors)."""

    def __init__(self, code: int, status: int | None, url: str):
        super().__init__(f"SGS series {code} failed with status {status}: {url}")
        self.code = code
        self.status = status
        self.url = url


def build_url(code: int, start: date, end: date) -> str:
    return (
        BASE_URL.format(code=code)
        + f"?formato=json&dataInicial={start:%d/%m/%Y}&dataFinal={end:%d/%m/%Y}"
    )


def split_windows(start: date, end: date, max_years: int = 10) -> list[tuple[date, date]]:
    """Contiguous, non-overlapping windows of at most max_years; last ends at end."""
    windows = []
    cursor = start
    while cursor <= end:
        try:
            next_start = cursor.replace(year=cursor.year + max_years)
        except ValueError:  # Feb 29 -> Mar 1 of the target year
            next_start = date(cursor.year + max_years, 3, 1)
        window_end = min(next_start - timedelta(days=1), end)
        windows.append((cursor, window_end))
        cursor = window_end + timedelta(days=1)
    return windows


def parse_response(
    payload: list[dict], end: date | None = None
) -> tuple[pd.DataFrame, int, int]:
    """Build a Data/Valor frame; returns (df, dropped_invalid, dropped_future).

    dropped_invalid: unparseable dates and blank/"-"/non-numeric values.
    dropped_future: valid rows dated after `end`. Duplicate dates keep the
    last row (not counted in either).
    """
    if not payload:
        empty = pd.DataFrame(
            {"Data": pd.Series(dtype="datetime64[ns]"), "Valor": pd.Series(dtype="float64")}
        )
        return empty, 0, 0
    raw = pd.DataFrame(payload)
    df = pd.DataFrame(
        {
            "Data": pd.to_datetime(raw["data"], format="%d/%m/%Y", errors="coerce"),
            "Valor": pd.to_numeric(raw["valor"], errors="coerce").astype("float64"),
        }
    )
    valid = df["Data"].notna() & df["Valor"].notna()
    keep = valid.copy()
    if end is not None:
        keep &= df["Data"] <= pd.Timestamp(end)
    dropped_invalid = int((~valid).sum())
    dropped_future = int((valid & ~keep).sum())
    df = (
        df[keep]
        .drop_duplicates(subset="Data", keep="last")
        .sort_values("Data")
        .reset_index(drop=True)
    )
    return df, dropped_invalid, dropped_future


def _get_json(code, url, session, retries, sleep):
    """GET with backoff (1s, 2s, 4s...); 404 -> [].

    Retried: status >= 500, network errors and a 2xx/3xx body that is not
    valid JSON. Other 4xx fail immediately.
    """
    status = None
    for attempt in range(retries + 1):
        if attempt:
            sleep(2 ** (attempt - 1))
        try:
            response = session.get(url, timeout=TIMEOUT)
        except requests.RequestException:
            status = None
            continue
        status = response.status_code
        if status == 404:  # no data in this window
            return []
        if status < 400:
            try:
                return response.json()
            except ValueError:  # includes requests.JSONDecodeError
                continue
        if status < 500:
            break
    raise SGSError(code, status, url)


def fetch_series(
    code: int,
    start: date,
    end: date,
    daily: bool,
    session=None,
    retries: int = 3,
    sleep=time.sleep,
) -> tuple[pd.DataFrame, int, int]:
    """Fetch a series; returns (df, dropped_invalid, dropped_future).

    Daily series are split into windows of at most 10 years.
    """
    session = session or requests.Session()
    windows = split_windows(start, end) if daily else [(start, end)]
    frames, total_invalid, total_future = [], 0, 0
    for w_start, w_end in windows:
        url = build_url(code, w_start, w_end)
        payload = _get_json(code, url, session, retries, sleep)
        df, invalid, future = parse_response(payload, end=end)
        total_invalid += invalid
        total_future += future
        if not df.empty:
            frames.append(df)
    if not frames:
        return parse_response([])[0], total_invalid, total_future
    result = (
        pd.concat(frames, ignore_index=True)
        .drop_duplicates(subset="Data", keep="last")
        .sort_values("Data")
        .reset_index(drop=True)
    )
    return result, total_invalid, total_future
