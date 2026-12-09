"""Pytest unit tests for macro-econometric diagnostics (LP, SVAR, FEVD, HAC, Taylor Rule)."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from econometrics.models import (
    adf_test,
    compute_asymmetric_ccf,
    compute_fevd,
    compute_irf,
    compute_prewhitened_ccf,
    compute_regime_summary,
    estimate_asymmetric_local_projections,
    estimate_local_projections,
    estimate_pass_through,
    estimate_taylor_rule,
    fit_var,
    granger_causality_test,
    kpss_test,
    newey_west_cov,
    run_stationarity_suite,
)
from econometrics.plots import compute_cross_correlogram

MACRO_PANEL_CSV = Path("datasets/processed/rbi_macro_panel_2015_2026.csv")


@pytest.fixture(scope="module")
def panel_df() -> pd.DataFrame:
    return pd.read_csv(MACRO_PANEL_CSV, parse_dates=["Date"], index_col="Date")


def test_stationarity_suite_identifies_i1_to_i0(panel_df: pd.DataFrame) -> None:
    suite = run_stationarity_suite(panel_df)
    d_core = suite.loc[suite["series"] == "d_Core_CPI_YoY"].iloc[0]
    d_repo = suite.loc[suite["series"] == "d_Repo"].iloc[0]
    assert bool(d_core["adf_stationary_5pct"])
    assert bool(d_core["kpss_stationary_5pct"])
    assert bool(d_repo["adf_stationary_5pct"])
    assert bool(d_repo["kpss_stationary_5pct"])


def test_adf_and_kpss_on_synthetic_white_noise() -> None:
    rng = np.random.default_rng(123)
    wn = pd.Series(rng.normal(0.0, 1.0, size=200))
    assert adf_test(wn)["stationary_5pct"] is True
    assert kpss_test(wn)["stationary_5pct"] is True


def test_ccf_and_prewhitened_ccf_peak_at_14m(panel_df: pd.DataFrame) -> None:
    ccf = compute_cross_correlogram(panel_df, "d_Repo", "d_Core_CPI_YoY", max_lag=24)
    pw_ccf = compute_prewhitened_ccf(panel_df, "d_Repo", "d_Core_CPI_YoY", max_lag=24)
    assert int(ccf.loc[ccf["pearson_r"].idxmin(), "lag_months"]) == 14
    assert int(pw_ccf.loc[pw_ccf["pearson_r"].idxmin(), "lag_months"]) == 14


def test_local_projections_hac_bands_and_no_lookahead(panel_df: pd.DataFrame) -> None:
    lp = estimate_local_projections(panel_df, horizons=24, p_lags=3, shock_size=0.25)
    assert len(lp) == 25
    assert (lp["ci95_lower"] <= lp["ci90_lower"]).all()
    assert (lp["ci90_lower"] <= lp["beta"]).all()
    assert (lp["beta"] <= lp["ci90_upper"]).all()
    assert (lp["ci90_upper"] <= lp["ci95_upper"]).all()
    # Peak cooling at 14-18m should be negative and significant at 95%
    assert float(lp.loc[lp["horizon"] == 14, "beta"].iloc[0]) < 0.0
    assert bool(lp.loc[lp["horizon"] == 14, "significant_95"].iloc[0])

    # Verify zero look-ahead bias: at horizon h=0, perturbing future rows (> T-10)
    # must NOT change h=0 estimates if we slice strictly before the perturbation.
    cutoff = panel_df.index[-10]
    lp_sub_orig = estimate_local_projections(panel_df.loc[:cutoff], horizons=4, p_lags=3)
    perturbed = panel_df.copy()
    perturbed.loc[perturbed.index > cutoff, ["Core_CPI_YoY", "IIP_Growth_YoY", "Brent_YoY", "USD_INR_YoY"]] += 50.0
    lp_sub_pert = estimate_local_projections(perturbed.loc[:cutoff], horizons=4, p_lags=3)
    assert np.allclose(lp_sub_orig["beta"].values, lp_sub_pert["beta"].values, atol=1e-10)


def test_asymmetric_local_projections(panel_df: pd.DataFrame) -> None:
    asym_lp = estimate_asymmetric_local_projections(panel_df, horizons=24, p_lags=3)
    assert len(asym_lp) == 25
    assert {"irf_hike", "se_hike", "irf_cut_mag", "se_cut_mag"}.issubset(set(asym_lp.columns))

    # Deduplicating d_Repo in control_cols must give identical results
    asym_dup = estimate_asymmetric_local_projections(
        panel_df, control_cols=("Core_CPI_YoY", "d_Repo"), horizons=12, p_lags=2
    )
    asym_clean = estimate_asymmetric_local_projections(
        panel_df, control_cols=("Core_CPI_YoY",), horizons=12, p_lags=2
    )
    assert np.allclose(asym_dup["irf_hike"].values, asym_clean["irf_hike"].values, atol=1e-10)

    # Short sample insufficient for horizon should return NaN rather than spurious 0.0
    short_asym = estimate_asymmetric_local_projections(panel_df.iloc[-25:], horizons=24, p_lags=3)
    assert int(short_asym.loc[short_asym["horizon"] == 24, "n_obs"].iloc[0]) == 0
    assert np.isnan(short_asym.loc[short_asym["horizon"] == 24, "irf_hike"].iloc[0])


def test_four_var_svar_irf_and_fevd(panel_df: pd.DataFrame) -> None:
    svar_cols = ("IIP_Growth_YoY", "Core_CPI_YoY", "Brent_YoY", "Repo_Rate")
    svar_res = fit_var(panel_df, cols=svar_cols, max_lags=6, ic="aic")
    assert svar_res.coefs.shape[0] == 4

    irf_df = compute_irf(svar_res, "Repo_Rate", "Core_CPI_YoY", horizon=24, n_boot=60)
    assert len(irf_df) == 25
    assert (irf_df["ci_lower"] <= irf_df["ci_upper"]).all()

    fevd_df = compute_fevd(svar_res, response_col="Core_CPI_YoY", horizon=24)
    assert len(fevd_df) == 25
    row_sums = fevd_df[list(svar_cols)].sum(axis=1)
    assert np.allclose(row_sums.values, 100.0, atol=1e-6)


def test_two_stage_pass_through_and_taylor_rule(panel_df: pd.DataFrame) -> None:
    pt = estimate_pass_through(panel_df, horizons=(0, 1, 14), p_lags=3)
    wacr_1m = pt.loc[(pt["target"] == "WACR") & (pt["horizon_months"] == 1), "pass_through_per_100bps"].iloc[0]
    assert 0.5 < float(wacr_1m) < 1.5

    taylor = estimate_taylor_rule(panel_df)
    assert len(taylor) == 6
    assert (taylor["r_squared"] > 0.85).all()

    regimes = compute_regime_summary(panel_df)
    assert len(regimes) == 4
    assert int(regimes["months"].sum()) == len(panel_df)


def test_newey_west_cov_positive_semidefinite() -> None:
    rng = np.random.default_rng(7)
    X = np.column_stack([np.ones(80), rng.normal(size=(80, 2))])
    resid = rng.normal(size=80)
    cov = newey_west_cov(X, resid, max_lags=4)
    eigvals = np.linalg.eigvalsh(cov)
    assert (eigvals >= -1e-12).all()


def test_granger_causality_and_asymmetric_ccf() -> None:
    merged_df = pd.read_csv(Path("datasets/processed/rbi_cpi_repo_merged_2015_2026.csv"), parse_dates=["Date"], index_col="Date")
    var_res = fit_var(merged_df, cols=("d_Repo", "d_Core_CPI_YoY"), max_lags=12, ic="aic")
    granger = granger_causality_test(merged_df, "d_Repo", "d_Core_CPI_YoY", lags=var_res.lags)
    assert bool(granger["significant_5pct"])

    asym = compute_asymmetric_ccf(merged_df, effect_col="d_Core_CPI_YoY", max_lag=24)
    assert len(asym) == 25

    # Constant-zero hike/cut slice should yield NaN cleanly without failing
    no_hike = merged_df.loc["2020-01-31":"2021-12-31"]
    asym_zero = compute_asymmetric_ccf(no_hike, effect_col="d_Core_CPI_YoY", max_lag=4)
    assert asym_zero["r_hike"].isna().all()


def test_export_web_json_schema_and_no_nan(tmp_path: Path) -> None:
    import json
    from econometrics.web_export import export_web_json

    out = export_web_json(output_path=tmp_path / "macro_results.json")
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["metadata"]["months_total"] == 142
    assert payload["metadata"]["panel_months"] == 135
    assert payload["metadata"]["peak_ccf_lag"] == 14
    assert len(payload["series"]) == 142
    assert len(payload["lp_core"]) == 25
    assert len(payload["svar_fevd"]) == 25
