"""Pytest unit tests for the RBI/CPI/MoSPI data engineering pipeline."""

from pathlib import Path

import pandas as pd
import pytest
from pydantic import ValidationError

from econometrics.pipeline import (
    WEIGHT_CORE_2012,
    WEIGHT_CORE_2024,
    WEIGHT_ELEC_FUEL_2024,
    WEIGHT_FOOD_2012,
    WEIGHT_FOOD_2024,
    WEIGHT_FUEL_2012,
    WEIGHT_TRANSP_FUEL_2024,
    _fy_month_to_month_end,
    load_and_clean_repo_rate,
)
from econometrics.mospi_ingest import CPI_CACHE_FILES, MospiCPIRecord, MospiIIPRecord, fetch_mospi_cpi
from econometrics.rbi_fred_ingest import RBIRepoRecord

RAW_DIR = Path("datasets/raw")
PROCESSED_CSV = Path("datasets/processed/rbi_cpi_repo_merged_2015_2026.csv")
MACRO_PANEL_CSV = Path("datasets/processed/rbi_macro_panel_2015_2026.csv")


def test_basket_weights_sum_to_one() -> None:
    sum_2012 = WEIGHT_FOOD_2012 + WEIGHT_FUEL_2012 + WEIGHT_CORE_2012
    assert sum_2012 == pytest.approx(1.0, abs=1e-4)

    sum_2024 = (
        WEIGHT_FOOD_2024
        + WEIGHT_CORE_2024
        + WEIGHT_ELEC_FUEL_2024
        + WEIGHT_TRANSP_FUEL_2024
    )
    assert sum_2024 == pytest.approx(1.0, abs=1e-4)


def test_fy_month_to_month_end() -> None:
    assert _fy_month_to_month_end("2024-25", "Apr") == pd.Timestamp("2024-04-30")
    assert _fy_month_to_month_end("2024-25", "Feb") == pd.Timestamp("2025-02-28")
    assert _fy_month_to_month_end("2023-24", "Feb") == pd.Timestamp("2024-02-29")


def test_repo_rate_daily_ffill_covid_cuts() -> None:
    repo_df = load_and_clean_repo_rate(RAW_DIR, end_date=pd.Timestamp("2026-10-31"))
    assert float(repo_df.loc["2020-03-31", "Repo_Rate"]) == pytest.approx(4.40, abs=1e-2)
    assert float(repo_df.loc["2020-05-31", "Repo_Rate"]) == pytest.approx(4.00, abs=1e-2)


def test_merged_dataset_zero_nans_and_integrity() -> None:
    df = pd.read_csv(PROCESSED_CSV, parse_dates=["Date"], index_col="Date")
    assert len(df) >= 142
    assert int(df.isna().sum().sum()) == 0
    assert df.index.is_monotonic_increasing
    expected_cols = {
        "Headline_CPI_YoY",
        "Core_CPI_YoY",
        "Repo_Rate",
        "WACR",
        "GSec_10Y",
        "USD_INR",
        "Brent_Crude",
        "Real_Repo_Rate",
        "Core_Real_Repo_Rate",
        "d_Repo",
        "d_Repo_Hike",
        "d_Repo_Cut",
        "d_Core_CPI_YoY",
    }
    assert expected_cols.issubset(set(df.columns))
    reconstructed = (df["d_Repo_Hike"] + df["d_Repo_Cut"] - df["d_Repo"]).abs().max()
    assert float(reconstructed) == pytest.approx(0.0, abs=1e-4)


def test_macro_panel_zero_nans_and_iip_present() -> None:
    panel = pd.read_csv(MACRO_PANEL_CSV, parse_dates=["Date"], index_col="Date")
    assert len(panel) >= 135
    assert int(panel.isna().sum().sum()) == 0
    assert panel.index.is_monotonic_increasing
    assert {"IIP_Index", "IIP_Growth_YoY", "IIP_Output_Gap"}.issubset(set(panel.columns))


def test_pydantic_schema_validation() -> None:
    with pytest.raises(ValidationError):
        MospiCPIRecord(year=2024, month="NotAMonth", index=150.0, base_year="2012")
    with pytest.raises(ValidationError):
        MospiIIPRecord(year=2024, month="January", index=-5.0)
    with pytest.raises(ValidationError):
        RBIRepoRecord(effective_date="2024-01-01", repo_rate=30.0)


def test_mospi_cpi_cache_filenames_and_loading() -> None:
    for base_year, fname in CPI_CACHE_FILES.items():
        path = RAW_DIR / fname
        assert path.exists()
        df = fetch_mospi_cpi(base_year=base_year, cache_path=path, refresh=False)
        assert not df.empty
