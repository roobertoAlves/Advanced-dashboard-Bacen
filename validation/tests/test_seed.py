"""Testes da tabela-semente de indicadores (powerquery/seed)."""

from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
SEED_PATH = REPO_ROOT / "powerquery/seed/dim_indicador.csv"
FONTE_PATH = REPO_ROOT / "powerquery/seed/dim_fonte.csv"

EXPECTED_COLUMNS = [
    "IndicadorID",
    "CodigoSGS",
    "Name",
    "NomePT",
    "Category",
    "Unit",
    "Periodicity",
    "AggregationType",
    "ChangeType",
    "SeriesStart",
    "Description",
    "FonteID",
    "VerifiedOn",
]
EXPECTED_FONTE_COLUMNS = ["FonteID", "Institution", "System", "URL", "License"]

# Detector de mudancas na semente, nao prova de verificacao (a evidencia esta em docs/fontes-de-dados.md).
VERIFIED_CODES = {432, 1178, 4189, 4389, 433, 13522, 189, 20539, 21082, 20714, 27790, 1835, 27805, 1, 3546}
DAILY_CODES = {432, 1178, 4389, 1}


def _seed():
    return pd.read_csv(SEED_PATH)


def _fonte():
    return pd.read_csv(FONTE_PATH)


def test_seed_schema_and_domains():
    df = _seed()
    assert list(df.columns) == EXPECTED_COLUMNS
    assert df["IndicadorID"].is_unique and df["CodigoSGS"].is_unique
    assert set(df["Periodicity"]) <= {"Daily", "Monthly"}
    assert set(df["AggregationType"]) <= {"Last", "Average", "Sum"}
    assert set(df["ChangeType"]) <= {"Rate", "Stock", "Flow"}
    assert set(df["Category"]) <= {"Monetary", "Inflation", "Credit", "Banking", "FX", "External"}
    assert df["VerifiedOn"].notna().all()


def test_seed_has_no_missing_values():
    df = _seed()
    assert not df.isna().any().any()


def test_indicador_id_is_sequential_from_one():
    df = _seed()
    assert df["IndicadorID"].tolist() == list(range(1, len(df) + 1))


def test_seed_contains_only_verified_codes():
    df = _seed()
    assert set(df["CodigoSGS"]) == VERIFIED_CODES


def test_dates_are_iso_and_plausible():
    df = _seed()
    start = pd.to_datetime(df["SeriesStart"], format="%Y-%m-%d")
    verified = pd.to_datetime(df["VerifiedOn"], format="%Y-%m-%d")
    assert (start < verified).all()
    assert (verified == pd.Timestamp("2026-11-12")).all()


def test_rates_and_stocks_are_consistent():
    df = _seed()
    rates = df[df["ChangeType"] == "Rate"]
    assert rates["Unit"].str.startswith("%").all()
    stocks = df[df["ChangeType"] == "Stock"]
    assert not stocks["Unit"].str.startswith("%").any()


def test_every_category_is_covered():
    df = _seed()
    assert set(df["Category"]) == {"Monetary", "Inflation", "Credit", "Banking", "FX", "External"}


def test_text_is_ascii_without_accents():
    for path in (SEED_PATH, FONTE_PATH):
        path.read_text(encoding="utf-8").encode("ascii")


def test_fonte_schema_and_foreign_key():
    fonte = _fonte()
    assert list(fonte.columns) == EXPECTED_FONTE_COLUMNS
    assert fonte["FonteID"].is_unique
    assert set(_seed()["FonteID"]) <= set(fonte["FonteID"])
    institution = fonte.set_index("FonteID")["Institution"]
    assert "Banco Central" in institution.loc[1]
    assert "IBGE" in institution.loc[2]
    assert "FGV" in institution.loc[3]


def test_periodicity_by_code():
    df = _seed()
    daily = df[df["CodigoSGS"].isin(DAILY_CODES)]
    monthly = df[~df["CodigoSGS"].isin(DAILY_CODES)]
    assert set(daily["CodigoSGS"]) == DAILY_CODES
    assert (daily["Periodicity"] == "Daily").all()
    assert (monthly["Periodicity"] == "Monthly").all()


def test_description_has_no_review_flags():
    df = _seed()
    assert not df["Description"].str.contains("confirmar", case=False).any()


def test_inflation_sources_are_ibge_and_fgv():
    df = _seed().set_index("CodigoSGS")
    assert df.loc[433, "FonteID"] == 2
    assert df.loc[13522, "FonteID"] == 2
    assert df.loc[189, "FonteID"] == 3
