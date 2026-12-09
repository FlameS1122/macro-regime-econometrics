"""Export processed macro series and econometric diagnostics to JSON for the web UI."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

from econometrics.models import (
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
    run_stationarity_suite,
)
from econometrics.plots import compute_cross_correlogram


def _records(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Convert DataFrame to JSON-safe records with NaN/Inf coerced to None."""
    clean = df.replace([np.inf, -np.inf], np.nan)
    rows: List[Dict[str, Any]] = []
    for row in clean.to_dict(orient="records"):
        out: Dict[str, Any] = {}
        for k, v in row.items():
            if pd.isna(v):
                out[k] = None
            elif isinstance(v, (np.floating, float)):
                out[k] = round(float(v), 6)
            elif isinstance(v, (np.integer, int)):
                out[k] = int(v)
            elif isinstance(v, (np.bool_, bool)):
                out[k] = bool(v)
            else:
                out[k] = v
        rows.append(out)
    return rows


def build_web_payload(
    merged_csv: Path = Path("datasets/processed/rbi_cpi_repo_merged_2015_2026.csv"),
    panel_csv: Path = Path("datasets/processed/rbi_macro_panel_2015_2026.csv"),
    max_lag: int = 24,
) -> Dict[str, Any]:
    merged_df = pd.read_csv(merged_csv, parse_dates=["Date"], index_col="Date")
    panel_df = pd.read_csv(panel_csv, parse_dates=["Date"], index_col="Date")

    series_df = merged_df.copy()
    series_df.insert(0, "date", series_df.index.strftime("%Y-%m-%d"))
    series_df.insert(1, "label", series_df.index.strftime("%b %Y").str.upper())

    iip_map = panel_df[["IIP_Index", "IIP_Growth_YoY", "IIP_Output_Gap"]].reindex(merged_df.index)
    series_df["IIP_Index"] = iip_map["IIP_Index"]
    series_df["IIP_Growth_YoY"] = iip_map["IIP_Growth_YoY"]
    series_df["IIP_Output_Gap"] = iip_map["IIP_Output_Gap"]

    ccf_headline = compute_cross_correlogram(merged_df, "d_Repo", "d_CPI_YoY", max_lag=max_lag)
    ccf_core = compute_cross_correlogram(merged_df, "d_Repo", "d_Core_CPI_YoY", max_lag=max_lag)
    ccf_core_pw = compute_prewhitened_ccf(merged_df, "d_Repo", "d_Core_CPI_YoY", max_lag=max_lag)
    ccf_asym = compute_asymmetric_ccf(merged_df, effect_col="d_Core_CPI_YoY", max_lag=max_lag)

    lp_core = estimate_local_projections(panel_df, "d_Repo", "Core_CPI_YoY", horizons=max_lag, p_lags=3, shock_size=0.25)
    lp_headline = estimate_local_projections(panel_df, "d_Repo", "Headline_CPI_YoY", horizons=max_lag, p_lags=3, shock_size=0.25)
    asym_lp = estimate_asymmetric_local_projections(panel_df, "Core_CPI_YoY", horizons=max_lag, p_lags=3, shock_size=0.25)
    asym_lp["ci90_hike_lower"] = asym_lp["irf_hike"] - 1.6449 * asym_lp["se_hike"]
    asym_lp["ci90_hike_upper"] = asym_lp["irf_hike"] + 1.6449 * asym_lp["se_hike"]
    asym_lp["ci90_cut_lower"] = asym_lp["irf_cut_mag"] - 1.6449 * asym_lp["se_cut_mag"]
    asym_lp["ci90_cut_upper"] = asym_lp["irf_cut_mag"] + 1.6449 * asym_lp["se_cut_mag"]

    svar = fit_var(panel_df, ("IIP_Growth_YoY", "Core_CPI_YoY", "Brent_YoY", "Repo_Rate"), max_lags=6, ic="aic")
    svar_irf = compute_irf(svar, "Repo_Rate", "Core_CPI_YoY", horizon=max_lag, shock_size=0.25, n_boot=400, seed=42)
    svar_fevd = compute_fevd(svar, "Core_CPI_YoY", horizon=max_lag)

    pass_through = estimate_pass_through(panel_df, horizons=(0, 1, 3, 6, 12, 14, 18), p_lags=3)
    stationarity = run_stationarity_suite(
        panel_df,
        cols=("Headline_CPI_YoY", "Core_CPI_YoY", "Repo_Rate", "IIP_Growth_YoY", "d_CPI_YoY", "d_Core_CPI_YoY", "d_Repo"),
    )
    taylor_rule = estimate_taylor_rule(panel_df)
    regimes = compute_regime_summary(merged_df)

    peak_cpi_idx = merged_df["Headline_CPI_YoY"].idxmax()
    low_cpi_idx = merged_df["Headline_CPI_YoY"].idxmin()
    peak_ccf_row = ccf_core.loc[ccf_core["pearson_r"].idxmin()]

    metadata = {
        "months_total": int(len(merged_df)),
        "panel_months": int(len(panel_df)),
        "start_date": merged_df.index.min().strftime("%Y-%m-%d"),
        "end_date": merged_df.index.max().strftime("%Y-%m-%d"),
        "panel_end_date": panel_df.index.max().strftime("%Y-%m-%d"),
        "latest_repo_rate": round(float(merged_df["Repo_Rate"].iloc[-1]), 2),
        "latest_headline_cpi": round(float(merged_df["Headline_CPI_YoY"].iloc[-1]), 2),
        "latest_core_cpi": round(float(merged_df["Core_CPI_YoY"].iloc[-1]), 2),
        "headline_mean": round(float(merged_df["Headline_CPI_YoY"].mean()), 2),
        "headline_std": round(float(merged_df["Headline_CPI_YoY"].std()), 2),
        "core_mean": round(float(merged_df["Core_CPI_YoY"].mean()), 2),
        "core_std": round(float(merged_df["Core_CPI_YoY"].std()), 2),
        "food_std": round(float(merged_df["Food_CPI_YoY"].std()), 2),
        "food_min": round(float(merged_df["Food_CPI_YoY"].min()), 2),
        "food_max": round(float(merged_df["Food_CPI_YoY"].max()), 2),
        "repo_mean": round(float(merged_df["Repo_Rate"].mean()), 2),
        "real_rate_mean": round(float(merged_df["Real_Repo_Rate"].mean()), 2),
        "real_rate_min": round(float(merged_df["Real_Repo_Rate"].min()), 2),
        "breaches_gt6": int((merged_df["Headline_CPI_YoY"] > 6.0).sum()),
        "breaches_lt2": int((merged_df["Headline_CPI_YoY"] < 2.0).sum()),
        "peak_cpi_value": round(float(merged_df.loc[peak_cpi_idx, "Headline_CPI_YoY"]), 2),
        "peak_cpi_label": peak_cpi_idx.strftime("%b %Y").upper(),
        "low_cpi_value": round(float(merged_df.loc[low_cpi_idx, "Headline_CPI_YoY"]), 2),
        "low_cpi_label": low_cpi_idx.strftime("%b %Y").upper(),
        "peak_ccf_lag": int(peak_ccf_row["lag_months"]),
        "peak_ccf_r": round(float(peak_ccf_row["pearson_r"]), 4),
        "peak_ccf_p": round(float(peak_ccf_row["p_value"]), 4),
        "svar_lags": int(svar.lags),
        "svar_fevd_repo_h24": round(float(svar_fevd.loc[svar_fevd["horizon"] == 24, "Repo_Rate"].iloc[0]), 2),
    }

    return {
        "metadata": metadata,
        "series": _records(series_df),
        "ccf_headline": _records(ccf_headline),
        "ccf_core": _records(ccf_core),
        "ccf_core_prewhitened": _records(ccf_core_pw),
        "ccf_asymmetric": _records(ccf_asym),
        "lp_core": _records(lp_core),
        "lp_headline": _records(lp_headline),
        "lp_asymmetric": _records(asym_lp),
        "svar_irf": _records(svar_irf),
        "svar_fevd": _records(svar_fevd),
        "pass_through": _records(pass_through),
        "stationarity": _records(stationarity),
        "taylor_rule": _records(taylor_rule),
        "regimes": _records(regimes),
    }


def export_web_json(
    output_path: Path = Path("frontend/public/macro_results.json"),
    merged_csv: Path = Path("datasets/processed/rbi_cpi_repo_merged_2015_2026.csv"),
    panel_csv: Path = Path("datasets/processed/rbi_macro_panel_2015_2026.csv"),
) -> Path:
    payload = build_web_payload(merged_csv=merged_csv, panel_csv=panel_csv)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2, allow_nan=False), encoding="utf-8")
    return output_path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", type=Path, default=Path("frontend/public/macro_results.json"))
    ap.add_argument("--merged-csv", type=Path, default=Path("datasets/processed/rbi_cpi_repo_merged_2015_2026.csv"))
    ap.add_argument("--panel-csv", type=Path, default=Path("datasets/processed/rbi_macro_panel_2015_2026.csv"))
    args = ap.parse_args()
    out = export_web_json(args.output, args.merged_csv, args.panel_csv)
    print(f"Exported web JSON: {out}")
