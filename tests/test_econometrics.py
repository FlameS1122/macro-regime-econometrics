"""Unit tests for macro-econometric diagnostics & visualizations."""

import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from src.econometrics import (
    adf_test,
    compute_asymmetric_ccf,
    compute_irf,
    compute_prewhitened_ccf,
    compute_regime_summary,
    estimate_taylor_rule,
    fit_var,
    granger_causality_test,
    kpss_test,
    run_stationarity_suite,
)
from src.visualize import compute_cross_correlogram

PROCESSED_CSV = Path("data/processed/rbi_cpi_repo_merged_2015_2026.csv")


class TestEconometrics(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.df = pd.read_csv(PROCESSED_CSV, parse_dates=["Date"], index_col="Date")

    def test_stationarity_suite_identifies_i1_to_i0(self) -> None:
        suite = run_stationarity_suite(self.df)
        d_core = suite.loc[suite["series"] == "d_Core_CPI_YoY"].iloc[0]
        d_repo = suite.loc[suite["series"] == "d_Repo"].iloc[0]
        self.assertTrue(bool(d_core["adf_stationary_5pct"]))
        self.assertTrue(bool(d_core["kpss_stationary_5pct"]))
        self.assertTrue(bool(d_repo["adf_stationary_5pct"]))
        self.assertTrue(bool(d_repo["kpss_stationary_5pct"]))

    def test_adf_and_kpss_on_synthetic_white_noise(self) -> None:
        rng = np.random.default_rng(123)
        wn = pd.Series(rng.normal(0.0, 1.0, size=200))
        self.assertTrue(adf_test(wn)["stationary_5pct"])
        self.assertTrue(kpss_test(wn)["stationary_5pct"])

    def test_ccf_and_prewhitened_ccf_peak_at_14m(self) -> None:
        ccf = compute_cross_correlogram(self.df, "d_Repo", "d_Core_CPI_YoY", max_lag=24)
        pw_ccf = compute_prewhitened_ccf(self.df, "d_Repo", "d_Core_CPI_YoY", max_lag=24)
        self.assertEqual(int(ccf.loc[ccf["pearson_r"].idxmin(), "lag_months"]), 14)
        self.assertEqual(int(pw_ccf.loc[pw_ccf["pearson_r"].idxmin(), "lag_months"]), 14)

    def test_var_granger_and_irf(self) -> None:
        var_res = fit_var(self.df, cols=("d_Repo", "d_Core_CPI_YoY"), max_lags=12, ic="aic")
        granger = granger_causality_test(self.df, "d_Repo", "d_Core_CPI_YoY", lags=var_res.lags)
        self.assertTrue(bool(granger["significant_5pct"]))

        irf_df = compute_irf(var_res, "d_Repo", "d_Core_CPI_YoY", horizon=24, n_boot=100)
        self.assertEqual(len(irf_df), 25)
        self.assertTrue((irf_df["ci_lower"] <= irf_df["ci_upper"]).all())

    def test_asymmetric_ccf_and_taylor_rule_and_regimes(self) -> None:
        asym = compute_asymmetric_ccf(self.df, effect_col="d_Core_CPI_YoY", max_lag=24)
        self.assertEqual(len(asym), 25)

        taylor = estimate_taylor_rule(self.df)
        self.assertEqual(len(taylor), 4)
        self.assertTrue((taylor["r_squared"] > 0.9).all())

        regimes = compute_regime_summary(self.df)
        self.assertEqual(len(regimes), 4)
        self.assertEqual(int(regimes["months"].sum()), len(self.df))


if __name__ == "__main__":
    unittest.main()
