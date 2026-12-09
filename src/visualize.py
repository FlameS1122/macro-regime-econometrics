"""Publication-quality 300-DPI figure generators for RBI/CPI/Macro econometrics."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Tuple

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from src.econometrics import (
    _safe_pearsonr,
    compute_fevd,
    compute_irf,
    estimate_asymmetric_local_projections,
    estimate_local_projections,
    estimate_pass_through,
    fit_var,
)


def _style() -> None:
    plt.rcParams.update({
        "figure.facecolor": "white", "axes.facecolor": "white", "axes.edgecolor": "#CCCCCC",
        "axes.grid": True, "grid.color": "#E6E6E6", "grid.linestyle": "--", "grid.linewidth": 0.6,
        "font.size": 10, "axes.titlesize": 12, "axes.titleweight": "bold",
        "legend.frameon": True, "legend.facecolor": "white", "legend.edgecolor": "#DDDDDD",
    })


def _save(fig: plt.Figure, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=300)
    plt.close(fig)
    return path


def compute_cross_correlogram(df: pd.DataFrame, cause_col: str = "d_Repo", effect_col: str = "d_CPI_YoY", max_lag: int = 24) -> pd.DataFrame:
    rows = []
    for k in range(max_lag + 1):
        paired = pd.concat([df[cause_col], df[effect_col].shift(-k)], axis=1).dropna()
        r_val, p_val = _safe_pearsonr(paired.iloc[:, 0], paired.iloc[:, 1])
        ci = 1.96 / np.sqrt(len(paired))
        rows.append({"lag_months": k, "pearson_r": r_val, "p_value": p_val, "n_obs": len(paired), "ci_95": float(ci), "significant": bool(not np.isnan(r_val) and abs(r_val) > ci)})
    return pd.DataFrame(rows)


def plot_regime_timeline(df: pd.DataFrame, output_path: Path) -> Path:
    _style()
    fig, ax = plt.subplots(figsize=(13.5, 6.0))
    ax.axhspan(2.0, 6.0, color="#DCEEF8", alpha=0.55, label="RBI FIT Band (2%–6%)")
    ax.axhline(4.0, color="#4A7C9B", linestyle="--", linewidth=1.1, label="Target (4.0%)")
    ax.fill_between(df.index, 6.0, df["Headline_CPI_YoY"], where=(df["Headline_CPI_YoY"] > 6.0), color="#D9534F", alpha=0.22, interpolate=True, label="Breach (> 6%)")
    ax.plot(df.index, df["Headline_CPI_YoY"], color="#C0392B", linewidth=2.1, label="Headline CPI YoY (%)")
    ax.step(df.index, df["Repo_Rate"], where="post", color="#1B365D", linewidth=2.3, label="Policy Repo Rate (%)")
    ax.set_title(f"Indian Headline CPI Inflation vs. RBI Policy Repo Rate ({df.index.min().year}–{df.index.max().year})")
    ax.set_ylabel("Annual Rate / YoY (%)")
    ax.set_ylim(-0.2, 9.6)
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.legend(loc="lower left", ncol=2)
    plt.tight_layout()
    return _save(fig, output_path)


def plot_headline_vs_core(df: pd.DataFrame, output_path: Path) -> Path:
    _style()
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(13.5, 8.0), sharex=True, gridspec_kw={"height_ratios": [1.3, 1.0]})
    ax1.axhspan(2.0, 6.0, color="#DCEEF8", alpha=0.45, label="FIT Band (2%–6%)")
    ax1.plot(df.index, df["Food_CPI_YoY"], color="#E67E22", linewidth=1.3, alpha=0.75, linestyle="-.", label="Food CPI (YoY %)")
    ax1.plot(df.index, df["Headline_CPI_YoY"], color="#C0392B", linewidth=2.0, label="Headline CPI (YoY %)")
    ax1.plot(df.index, df["Core_CPI_YoY"], color="#1B365D", linewidth=2.2, label="Core CPI (YoY %)")
    ax1.set_title("Supply Shocks vs. Underlying Demand: Headline, Core, and Food CPI")
    ax1.set_ylabel("YoY (%)")
    ax1.legend(loc="upper right", ncol=2)

    ax2.axhline(0.0, color="#222222", linewidth=1.0)
    ax2.fill_between(df.index, 0.0, df["Real_Repo_Rate"], where=(df["Real_Repo_Rate"] >= 0), color="#2E86AB", alpha=0.35, interpolate=True, label="Positive Real Rate")
    ax2.fill_between(df.index, 0.0, df["Real_Repo_Rate"], where=(df["Real_Repo_Rate"] < 0), color="#D9534F", alpha=0.35, interpolate=True, label="Negative Real Rate")
    ax2.plot(df.index, df["Real_Repo_Rate"], color="#1F4E78", linewidth=1.8, label="Real Rate (Headline)")
    ax2.plot(df.index, df["Core_Real_Repo_Rate"], color="#117A65", linewidth=1.5, linestyle="--", label="Real Rate (Core)")
    ax2.set_title("Ex-Post Real Policy Repo Rate")
    ax2.set_ylabel("Real Rate (%)")
    ax2.xaxis.set_major_locator(mdates.YearLocator())
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax2.legend(loc="lower left", ncol=2)
    plt.tight_layout()
    return _save(fig, output_path)


def plot_transmission_lag(df: pd.DataFrame, output_path: Path, max_lag: int = 24) -> Tuple[Path, pd.DataFrame, pd.DataFrame]:
    _style()
    ccf_h = compute_cross_correlogram(df, "d_Repo", "d_CPI_YoY", max_lag=max_lag)
    ccf_c = compute_cross_correlogram(df, "d_Repo", "d_Core_CPI_YoY", max_lag=max_lag)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 5.2), sharey=True)
    for ax, ccf, title in [(ax1, ccf_h, "Headline CPI CCF"), (ax2, ccf_c, "Core CPI CCF")]:
        lags, r_vals, ci = ccf["lag_months"].values, ccf["pearson_r"].values, ccf["ci_95"].values
        colors = ["#C0392B" if (s and r < 0) else ("#2E86AB" if s else "#95A5A6") for s, r in zip(ccf["significant"], r_vals)]
        ax.bar(lags, r_vals, color=colors, width=0.68)
        ax.plot(lags, ci, color="#1B365D", linestyle="--", linewidth=1.1, label="95% Bounds")
        ax.plot(lags, -ci, color="#1B365D", linestyle="--", linewidth=1.1)
        ax.axhline(0.0, color="#222222", linewidth=0.9)
        ax.set_title(title)
        ax.set_xlabel("Lag k (Months)")
        ax.set_xticks(range(0, max_lag + 1, 2))
        ax.legend(loc="upper right")
    ax1.set_ylabel("Pearson r")
    plt.tight_layout()
    return _save(fig, output_path), ccf_h, ccf_c


def plot_econometric_diagnostics(df: pd.DataFrame, output_path: Path, max_lag: int = 24) -> Tuple[Path, pd.DataFrame, pd.DataFrame]:
    _style()
    lp_df = estimate_local_projections(df, horizons=max_lag, p_lags=3, shock_size=0.25)
    asym_lp = estimate_asymmetric_local_projections(df, horizons=max_lag, p_lags=3, shock_size=0.25)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.4))

    h = lp_df["horizon"].values
    ax1.fill_between(h, lp_df["ci95_lower"], lp_df["ci95_upper"], color="#2E86AB", alpha=0.18, label="95% HAC")
    ax1.fill_between(h, lp_df["ci90_lower"], lp_df["ci90_upper"], color="#2E86AB", alpha=0.33, label="90% HAC")
    ax1.plot(h, lp_df["beta"], color="#1B365D", linewidth=2.2, marker="o", markersize=3.5, label="+25 bps Repo Shock")
    ax1.axhline(0.0, color="#222222", linewidth=0.9)
    ax1.set_title("Jordà Local Projections: Core CPI Response")
    ax1.set_xlabel("Horizon (Months)")
    ax1.set_ylabel("Δ Core CPI YoY (pp)")
    ax1.legend(loc="lower left")

    ah = asym_lp["horizon"].values
    ax2.plot(ah, asym_lp["irf_hike"], color="#C0392B", linewidth=2.1, marker="o", markersize=3.5, label="Rate Hikes (+25 bps)")
    ax2.plot(ah, asym_lp["irf_cut_mag"], color="#2E86AB", linewidth=2.1, linestyle="--", marker="s", markersize=3.5, label="Rate Cuts (25 bps mag.)")
    ax2.axhline(0.0, color="#222222", linewidth=0.9)
    ax2.set_title("Asymmetric Local Projections: Hikes vs. Cuts")
    ax2.set_xlabel("Horizon (Months)")
    ax2.set_ylabel("Δ Core CPI YoY (pp)")
    ax2.legend(loc="lower left")
    plt.tight_layout()
    return _save(fig, output_path), lp_df, asym_lp


def plot_svar_fevd_and_passthrough(df: pd.DataFrame, output_path: Path, max_lag: int = 24) -> Tuple[Path, pd.DataFrame, pd.DataFrame]:
    _style()
    svar_res = fit_var(df, cols=("IIP_Growth_YoY", "Core_CPI_YoY", "Brent_YoY", "Repo_Rate"), max_lags=6, ic="aic")
    irf_df = compute_irf(svar_res, "Repo_Rate", "Core_CPI_YoY", horizon=max_lag, shock_size=0.25, n_boot=300)
    fevd_df = compute_fevd(svar_res, "Core_CPI_YoY", horizon=max_lag)
    pt_df = estimate_pass_through(df)

    fig, (ax1, ax2, ax3) = plt.subplots(1, 3, figsize=(16.8, 5.0))
    ax1.fill_between(irf_df["horizon"], irf_df["ci_lower"], irf_df["ci_upper"], color="#2E86AB", alpha=0.22, label="95% Boot CI")
    ax1.plot(irf_df["horizon"], irf_df["irf"], color="#1B365D", linewidth=2.0, marker="o", markersize=3.2, label="+25 bps Shock")
    ax1.axhline(0.0, color="#222222", linewidth=0.9)
    ax1.set_title(f"4-Var SVAR({svar_res.lags}) Cholesky IRF")
    ax1.set_xlabel("Horizon (Months)")
    ax1.set_ylabel("Core CPI YoY (pp)")
    ax1.legend(loc="lower left", fontsize=8.5)

    ax2.stackplot(
        fevd_df["horizon"], fevd_df["Core_CPI_YoY"], fevd_df["IIP_Growth_YoY"], fevd_df["Brent_YoY"], fevd_df["Repo_Rate"],
        labels=["Core CPI", "IIP Growth", "Brent Crude", "Policy Repo"], colors=["#BDC3C7", "#5DADE2", "#E67E22", "#C0392B"], alpha=0.85,
    )
    ax2.set_title("Core CPI FEVD (%)")
    ax2.set_xlabel("Horizon (Months)")
    ax2.set_ylim(0, 100)
    ax2.legend(loc="lower left", fontsize=8.2)

    for target, label, color in [("WACR", "WACR", "#1B365D"), ("GSec_10Y", "10Y G-Sec", "#2E86AB"), ("Core_CPI_YoY", "Core CPI", "#C0392B")]:
        sub = pt_df[pt_df["target"] == target]
        ax3.plot(sub["horizon_months"], sub["pass_through_per_100bps"], color=color, marker="o", linewidth=2.0, label=label)
    ax3.axhline(0.0, color="#222222", linewidth=0.9)
    ax3.axhline(1.0, color="#7F8C8D", linestyle=":", linewidth=1.0, label="1:1 Pass-Through")
    ax3.set_title("Two-Stage Pass-Through (+100 bps)")
    ax3.set_xlabel("Horizon (Months)")
    ax3.legend(loc="lower left", fontsize=8.2)
    plt.tight_layout()
    return _save(fig, output_path), fevd_df, pt_df


def generate_all_figures(
    csv_path: Path = Path("data/processed/rbi_cpi_repo_merged_2015_2026.csv"),
    macro_panel_path: Path = Path("data/processed/rbi_macro_panel_2015_2026.csv"),
    figures_dir: Path = Path("figures"),
    max_lag: int = 24,
) -> Tuple[Path, Path, Path, Path, Path]:
    df = pd.read_csv(csv_path, parse_dates=["Date"], index_col="Date")
    panel = pd.read_csv(macro_panel_path, parse_dates=["Date"], index_col="Date")
    return (
        plot_regime_timeline(df, figures_dir / "01_regime_timeline.png"),
        plot_headline_vs_core(df, figures_dir / "02_headline_vs_core.png"),
        plot_transmission_lag(df, figures_dir / "03_transmission_lag.png", max_lag=max_lag)[0],
        plot_econometric_diagnostics(panel, figures_dir / "04_econometric_diagnostics.png", max_lag=max_lag)[0],
        plot_svar_fevd_and_passthrough(panel, figures_dir / "05_svar_fevd_passthrough.png", max_lag=max_lag)[0],
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv-path", type=Path, default=Path("data/processed/rbi_cpi_repo_merged_2015_2026.csv"))
    ap.add_argument("--macro-panel-path", type=Path, default=Path("data/processed/rbi_macro_panel_2015_2026.csv"))
    ap.add_argument("--figures-dir", type=Path, default=Path("figures"))
    ap.add_argument("--max-lag", type=int, default=24)
    args = ap.parse_args()
    for p in generate_all_figures(args.csv_path, args.macro_panel_path, args.figures_dir, args.max_lag):
        print(f"Saved: {p}")
