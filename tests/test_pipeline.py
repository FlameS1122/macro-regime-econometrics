"""Unit tests for the RBI/CPI data engineering pipeline."""

import unittest
from pathlib import Path

import pandas as pd

from src.data_pipeline import (
    WEIGHT_CORE_2012,
    WEIGHT_CORE_2024,
    WEIGHT_ELEC_FUEL_2024,
    WEIGHT_FOOD_2012,
    WEIGHT_FOOD_2024,
    WEIGHT_FUEL_2012,
    WEIGHT_TRANSP_FUEL_2024,
    _fy_month_to_month_end,
    build_merged_dataset,
    load_and_clean_repo_rate,
)

RAW_DIR = Path("data/raw")
PROCESSED_CSV = Path("data/processed/rbi_cpi_repo_merged_2015_2026.csv")


class TestDataPipeline(unittest.TestCase):
    def test_basket_weights_sum_to_one(self) -> None:
        sum_2012 = WEIGHT_FOOD_2012 + WEIGHT_FUEL_2012 + WEIGHT_CORE_2012
        self.assertAlmostEqual(sum_2012, 1.0, places=4)

        sum_2024 = (
            WEIGHT_FOOD_2024
            + WEIGHT_CORE_2024
            + WEIGHT_ELEC_FUEL_2024
            + WEIGHT_TRANSP_FUEL_2024
        )
        self.assertAlmostEqual(sum_2024, 1.0, places=3)

    def test_fy_month_to_month_end(self) -> None:
        self.assertEqual(_fy_month_to_month_end("2024-25", "Apr"), pd.Timestamp("2024-04-30"))
        self.assertEqual(_fy_month_to_month_end("2024-25", "Feb"), pd.Timestamp("2025-02-28"))
        self.assertEqual(_fy_month_to_month_end("2023-24", "Feb"), pd.Timestamp("2024-02-29"))

    def test_repo_rate_daily_ffill_covid_cuts(self) -> None:
        repo_df = load_and_clean_repo_rate(RAW_DIR, end_date=pd.Timestamp("2026-10-31"))
        # March 2020 unscheduled cut to 4.40%, May 2020 cut to 4.00%
        self.assertAlmostEqual(float(repo_df.loc["2020-03-31", "Repo_Rate"]), 4.40, places=2)
        self.assertAlmostEqual(float(repo_df.loc["2020-05-31", "Repo_Rate"]), 4.00, places=2)

    def test_merged_dataset_integrity(self) -> None:
        df = pd.read_csv(PROCESSED_CSV, parse_dates=["Date"], index_col="Date")
        self.assertGreaterEqual(len(df), 142)
        self.assertEqual(int(df.isna().sum().sum()), 0)
        self.assertTrue(df.index.is_monotonic_increasing)
        expected_cols = {
            "Headline_CPI_YoY",
            "Core_CPI_YoY",
            "Repo_Rate",
            "Real_Repo_Rate",
            "Core_Real_Repo_Rate",
            "d_Repo",
            "d_Repo_Hike",
            "d_Repo_Cut",
            "d_Core_CPI_YoY",
        }
        self.assertTrue(expected_cols.issubset(set(df.columns)))
        # Hike + Cut should reconstruct d_Repo
        reconstructed = (df["d_Repo_Hike"] + df["d_Repo_Cut"] - df["d_Repo"]).abs().max()
        self.assertAlmostEqual(float(reconstructed), 0.0, places=4)


if __name__ == "__main__":
    unittest.main()
