"""
Publication-Quality Visualization & Econometric Diagnostic Module.

Generates three 300-DPI figures saved to `figures/`:
1. `01_regime_timeline.png`: Headline CPI YoY (%) vs. Policy Repo Rate (%) with the
   RBI 2%–6% Flexible Inflation Targeting (FIT) tolerance band, 4% target line,
   and macro-regime annotations (2016 FIT adoption, 2020 COVID cuts, 2022–23 tightening,
   2025 disinflation & easing, 2026 re-tightening).
2. `02_headline_vs_core.png`: Top panel comparing Headline, Core, and Food CPI YoY (%)
   to separate demand-pull pressures from supply shocks; bottom panel showing the
   ex-post Real Policy Repo Rate (`Repo_Rate - Headline_CPI_YoY`) across regimes.
3. `03_transmission_lag.png`: Lead-lag Pearson cross-correlogram (`k = 0..24` months)
   for `Δ Repo_t` vs. `Δ Headline_CPI_{t+k}` and `Δ Core_CPI_{t+k}` with 95%
   Bartlett-style white-noise significance bounds (`±1.96 / sqrt(N)`).
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict, List, Tuple

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from src.econometrics import compute_asymmetric_ccf, compute_irf, fit_var


def _configure_style() -> None:
    """Apply clean, publication-grade typography and grid styling."""
    plt.rcParams.update(
        {
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": "#CCCCCC",
            "axes.linewidth": 0.8,
            "axes.grid": True,
            "grid.color": "#E6E6E6",
            "grid.linestyle": "--",
            "grid.linewidth": 0.6,
            "font.family": "sans-serif",
            "font.sans-serif": ["DejaVu Sans", "Arial", "Helvetica"],
            "font.size": 10,
            "axes.titlesize": 13,
            "axes.titleweight": "bold",
            "axes.labelsize": 10.5,
            "xtick.labelsize": 9.5,
            "ytick.labelsize": 9.5,
            "legend.frameon": True,
            "legend.facecolor": "white",
            "legend.edgecolor": "#DDDDDD",
            "legend.fontsize": 9.5,
        }
    )


def compute_cross_correlogram(
    df: pd.DataFrame,
    cause_col: str = "d_Repo",
    effect_col: str = "d_CPI_YoY",
    max_lag: int = 24,
) -> pd.DataFrame:
    """
    Compute Pearson cross-correlations between `cause_col(t)` and `effect_col(t+k)`.

    Uses stationary first-differenced series so results reflect genuine dynamic
    transmission rather than shared stochastic trends. Includes two-sided p-values
    and asymptotic 95% confidence bounds (`±1.96 / sqrt(N_k)`).
    """
    rows: List[Dict[str, float]] = []
    for k in range(0, max_lag + 1):
        paired = pd.concat([df[cause_col], df[effect_col].shift(-k)], axis=1).dropna()
        n_obs = len(paired)
        r_val, p_val = stats.pearsonr(paired.iloc[:, 0], paired.iloc[:, 1])
        ci_95 = 1.96 / np.sqrt(n_obs)
        rows.append(
            {
                "lag_months": k,
                "pearson_r": float(r_val),
                "p_value": float(p_val),
                "n_obs": int(n_obs),
                "ci_95": float(ci_95),
                "significant": bool(abs(r_val) > ci_95),
            }
        )
    return pd.DataFrame(rows)


def plot_regime_timeline(df: pd.DataFrame, output_path: Path) -> Path:
    """Plot Headline CPI YoY (%) vs. RBI Policy Repo Rate (%) with FIT band & regime annotations."""
    _configure_style()
    fig, ax = plt.subplots(figsize=(13.5, 6.2))

    # RBI 2%-6% Flexible Inflation Targeting tolerance band & 4% midpoint target
    ax.axhspan(2.0, 6.0, color="#DCEEF8", alpha=0.55, label="RBI FIT Tolerance Band (2%–6%)", zorder=1)
    ax.axhline(4.0, color="#4A7C9B", linestyle="--", linewidth=1.1, label="RBI Midpoint Target (4.0%)", zorder=2)

    # Highlight upper-band breaches (> 6%)
    ax.fill_between(
        df.index,
        6.0,
        df["Headline_CPI_YoY"],
        where=(df["Headline_CPI_YoY"] > 6.0),
        color="#D9534F",
        alpha=0.22,
        interpolate=True,
        label="Upper Band Breach (> 6%)",
        zorder=2,
    )

    ax.plot(
        df.index,
        df["Headline_CPI_YoY"],
        color="#C0392B",
        linewidth=2.1,
        label="Headline CPI Inflation (YoY %)",
        zorder=4,
    )
    ax.step(
        df.index,
        df["Repo_Rate"],
        where="post",
        color="#1B365D",
        linewidth=2.3,
        label="RBI Policy Repo Rate (%)",
        zorder=5,
    )

    # Regime annotations anchored to verified historical dates & values
    annotations: List[Tuple[str, Tuple[str, float], Tuple[str, float], str]] = [
        (
            "Oct 2016: FIT Framework\nAdopted (MPC Launch)",
            ("2016-10-31", 6.25),
            ("2016-01-31", 8.35),
            "left",
        ),
        (
            "2020: COVID Easing\n(Repo cut to 4.00%)",
            ("2020-05-31", 4.00),
            ("2019-06-30", 2.35),
            "center",
        ),
        (
            "Apr 2022: CPI Peak 7.79%\n→ +250 bps Tightening",
            ("2022-04-30", 7.79),
            ("2022-06-30", 8.75),
            "center",
        ),
        (
            "Oct 2025: Food Deflation\n(Headline 0.25% YoY)",
            ("2025-10-31", 0.25),
            ("2024-07-31", 1.05),
            "center",
        ),
        (
            "Oct 2026: 6.08% Breach\n& Hike to 5.50%",
            ("2026-10-31", 6.08),
            ("2025-09-30", 7.65),
            "center",
        ),
    ]

    start_yr = df.index.min().year
    end_yr = df.index.max().year
    for text, xy_str, xytext_str, ha in annotations:
        xy_ts = pd.Timestamp(xy_str[0])
        if not (df.index.min() <= xy_ts <= df.index.max()):
            continue
        xy = (xy_ts, xy_str[1])
        xytext = (pd.Timestamp(xytext_str[0]), xytext_str[1])
        ax.annotate(
            text,
            xy=xy,
            xytext=xytext,
            ha=ha,
            fontsize=8.6,
            fontweight="bold",
            color="#222222",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#BBBBBB", alpha=0.92),
            arrowprops=dict(arrowstyle="->", color="#555555", lw=1.0, connectionstyle="arc3,rad=0.08"),
            zorder=6,
        )

    ax.set_title(f"Indian Headline CPI Inflation vs. RBI Policy Repo Rate ({start_yr}–{end_yr})", pad=14)
    ax.set_ylabel("Annual Rate / YoY Inflation (%)")
    ax.set_ylim(-0.2, 9.6)
    ax.set_xlim(df.index.min() - pd.DateOffset(months=2), df.index.max() + pd.DateOffset(months=2))
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.legend(loc="lower left", ncol=2)

    fig.text(
        0.01,
        0.01,
        "Sources: RBI DBIE (Policy Repo Rate, Table 163) & MoSPI eSankhyiki (Combined CPI Base 2012=100 & 2024=100).",
        fontsize=8.2,
        color="#666666",
    )
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=300)
    plt.close(fig)
    return output_path


def plot_headline_vs_core(df: pd.DataFrame, output_path: Path) -> Path:
    """
    Plot Headline vs. Core vs. Food CPI YoY (%) and the Real Policy Repo Rate regime.

    Separates volatile supply-side food shocks from underlying demand-pull Core
    inflation and tracks how ex-post real interest rates shifted across cycles.
    """
    _configure_style()
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(13.5, 8.2), sharex=True, gridspec_kw={"height_ratios": [1.35, 1.0]}
    )

    # Top panel: Headline vs Core vs Food
    ax1.axhspan(2.0, 6.0, color="#DCEEF8", alpha=0.45, label="FIT Band (2%–6%)", zorder=1)
    ax1.axhline(4.0, color="#4A7C9B", linestyle="--", linewidth=0.9, zorder=2)

    ax1.plot(
        df.index,
        df["Food_CPI_YoY"],
        color="#E67E22",
        linewidth=1.35,
        alpha=0.72,
        linestyle="-.",
        label="Food & Beverages CPI (YoY %)",
        zorder=3,
    )
    ax1.plot(
        df.index,
        df["Headline_CPI_YoY"],
        color="#C0392B",
        linewidth=2.0,
        label="Headline CPI (YoY %)",
        zorder=4,
    )
    ax1.plot(
        df.index,
        df["Core_CPI_YoY"],
        color="#1B365D",
        linewidth=2.2,
        label="Core CPI Excl. Food & Fuel (YoY %)",
        zorder=5,
    )

    start_yr = df.index.min().year
    end_yr = df.index.max().year
    ax1.set_title(f"Supply Shocks vs. Underlying Demand: Headline, Core, and Food CPI Inflation ({start_yr}–{end_yr})", pad=12)
    ax1.set_ylabel("YoY Inflation (%)")
    ax1.set_ylim(-5.0, 13.5)
    ax1.legend(loc="upper right", ncol=2)

    # Bottom panel: Ex-post Real Policy Repo Rate
    ax2.axhline(0.0, color="#222222", linewidth=1.0, zorder=2)
    ax2.fill_between(
        df.index,
        0.0,
        df["Real_Repo_Rate"],
        where=(df["Real_Repo_Rate"] >= 0),
        color="#2E86AB",
        alpha=0.35,
        interpolate=True,
        label="Positive Real Rate (Restrictive / Neutral)",
        zorder=2,
    )
    ax2.fill_between(
        df.index,
        0.0,
        df["Real_Repo_Rate"],
        where=(df["Real_Repo_Rate"] < 0),
        color="#D9534F",
        alpha=0.35,
        interpolate=True,
        label="Negative Real Rate (Accommodative)",
        zorder=2,
    )
    ax2.plot(df.index, df["Real_Repo_Rate"], color="#1F4E78", linewidth=1.8, label="Ex-Post Real Rate (Headline)", zorder=4)
    if "Core_Real_Repo_Rate" in df.columns:
        ax2.plot(
            df.index,
            df["Core_Real_Repo_Rate"],
            color="#117A65",
            linewidth=1.5,
            linestyle="--",
            label="Ex-Post Real Rate (Core)",
            zorder=5,
        )
    ax2.set_title("Ex-Post Real Policy Repo Rate (Repo Rate − CPI YoY)", pad=10)
    ax2.set_ylabel("Real Rate (%)")
    ax2.set_ylim(-4.8, 6.2)
    ax2.set_xlim(df.index.min() - pd.DateOffset(months=2), df.index.max() + pd.DateOffset(months=2))
    ax2.xaxis.set_major_locator(mdates.YearLocator())
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax2.legend(loc="lower left", ncol=2)

    fig.text(
        0.01,
        0.01,
        "Note: Core CPI uses official weights (45.86% Food, 6.84% Fuel, 47.30% Core for Base 2012; RBI Base 2024 series/weights from Jan 2026).",
        fontsize=8.2,
        color="#666666",
    )
    plt.tight_layout(rect=[0, 0.03, 1, 1])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=300)
    plt.close(fig)
    return output_path


def plot_transmission_lag(
    df: pd.DataFrame, output_path: Path, max_lag: int = 24
) -> Tuple[Path, pd.DataFrame, pd.DataFrame]:
    """
    Plot lead-lag Pearson cross-correlograms (k = 0..24 months) for Headline & Core CPI.

    Tests `Corr(Δ Repo_t, Δ CPI_{t+k})` so negative correlations at lag `k` indicate
    that a Repo Rate hike at month `t` reduces inflation momentum `k` months later.
    """
    _configure_style()
    ccf_head = compute_cross_correlogram(df, "d_Repo", "d_CPI_YoY", max_lag=max_lag)
    ccf_core = compute_cross_correlogram(df, "d_Repo", "d_Core_CPI_YoY", max_lag=max_lag)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 5.5), sharey=True)

    panels = [
        (ax1, ccf_head, r"Headline Inflation: $\mathrm{Corr}(\Delta\,\mathrm{Repo}_t,\ \Delta\,\mathrm{Headline\ CPI}_{t+k})$"),
        (ax2, ccf_core, r"Core Inflation: $\mathrm{Corr}(\Delta\,\mathrm{Repo}_t,\ \Delta\,\mathrm{Core\ CPI}_{t+k})$"),
    ]

    for ax, ccf, title in panels:
        lags = ccf["lag_months"].values
        r_vals = ccf["pearson_r"].values
        ci = ccf["ci_95"].values
        sig = ccf["significant"].values

        colors = ["#C0392B" if (s and r < 0) else ("#2E86AB" if s else "#95A5A6") for s, r in zip(sig, r_vals)]
        ax.bar(lags, r_vals, color=colors, width=0.68, edgecolor="#333333", linewidth=0.5, zorder=3)
        ax.plot(lags, ci, color="#1B365D", linestyle="--", linewidth=1.1, label="95% Significance (±1.96/√N)", zorder=4)
        ax.plot(lags, -ci, color="#1B365D", linestyle="--", linewidth=1.1, zorder=4)
        ax.axhline(0.0, color="#222222", linewidth=0.9, zorder=2)

        # Annotate strongest negative transmission lag if significant
        neg_sig = ccf[ccf["significant"] & (ccf["pearson_r"] < 0)]
        if not neg_sig.empty:
            for _, row in neg_sig.iterrows():
                ax.annotate(
                    f"k={int(row['lag_months'])}m\nr={row['pearson_r']:.2f}\n(p={row['p_value']:.3f})",
                    xy=(row["lag_months"], row["pearson_r"]),
                    xytext=(row["lag_months"], row["pearson_r"] - 0.085),
                    ha="center",
                    fontsize=8.2,
                    fontweight="bold",
                    color="#922B21",
                )

        ax.set_title(title, pad=10, fontsize=11.5)
        ax.set_xlabel("Forward Lag k (Months after Policy Rate Change)")
        ax.set_xticks(range(0, max_lag + 1, 2))
        ax.set_ylim(-0.44, 0.30)
        ax.legend(loc="upper right")

    ax1.set_ylabel("Pearson Cross-Correlation (r)")
    fig.suptitle(
        f"Monetary Policy Transmission Lag Cross-Correlogram ({df.index.min().year}–{df.index.max().year}, First-Differenced Monthly Series)",
        fontsize=13.5,
        fontweight="bold",
        y=0.99,
    )
    fig.text(
        0.01,
        0.01,
        "Interpretation: Negative r at lag k indicates a Repo Rate hike at month t cools YoY inflation momentum k months later. Red bars exceed 95% bounds.",
        fontsize=8.3,
        color="#666666",
    )
    plt.tight_layout(rect=[0, 0.04, 1, 0.94])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=300)
    plt.close(fig)
    return output_path, ccf_head, ccf_core


def plot_econometric_diagnostics(
    df: pd.DataFrame, output_path: Path, max_lag: int = 24
) -> Tuple[Path, pd.DataFrame, pd.DataFrame]:
    """
    Plot VAR Cholesky Impulse Response (IRF) and Asymmetric Hike vs. Cut CCF.

    Left panel: Response of `Δ Core CPI YoY` to a `+25 bps` (`+0.25 pp`) `Δ Repo` shock
    with 95% residual-bootstrap confidence intervals.
    Right panel: Comparison of Core CPI response to Repo Rate hikes vs. cuts across lags 0..24.
    """
    _configure_style()
    var_res = fit_var(df, cols=("d_Repo", "d_Core_CPI_YoY"), max_lags=12, ic="aic")
    irf_df = compute_irf(
        var_res,
        impulse_col="d_Repo",
        response_col="d_Core_CPI_YoY",
        horizon=max_lag,
        shock_size=0.25,
    )
    asym_df = compute_asymmetric_ccf(df, effect_col="d_Core_CPI_YoY", max_lag=max_lag)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.0, 5.5))

    # Left panel: Cholesky IRF
    h = irf_df["horizon"].values
    ax1.fill_between(
        h,
        irf_df["ci_lower"].values,
        irf_df["ci_upper"].values,
        color="#2E86AB",
        alpha=0.22,
        label="95% Bootstrap CI",
        zorder=2,
    )
    ax1.plot(h, irf_df["irf"].values, color="#1B365D", linewidth=2.2, marker="o", markersize=3.8, label="Point IRF (+25 bps Repo Shock)", zorder=4)
    ax1.axhline(0.0, color="#222222", linewidth=0.9, zorder=3)
    ax1.set_title(f"VAR({var_res.lags}) Cholesky IRF: Δ Core CPI to +25 bps Repo Shock", pad=10, fontsize=11.5)
    ax1.set_xlabel("Horizon (Months After Shock)")
    ax1.set_ylabel("Response in Δ Core CPI YoY (pp)")
    ax1.set_xticks(range(0, max_lag + 1, 2))
    ax1.legend(loc="upper right")

    # Right panel: Asymmetric Hikes vs Cuts CCF
    lags = asym_df["lag_months"].values
    w = 0.36
    ax2.bar(lags - w / 2, asym_df["r_hike"].values, width=w, color="#C0392B", alpha=0.85, label="Rate Hikes (Δ Repo > 0)", zorder=3)
    ax2.bar(lags + w / 2, asym_df["r_cut_mag"].values, width=w, color="#2E86AB", alpha=0.85, label="Rate Cuts Magnitude (|Δ Repo < 0|)", zorder=3)
    ax2.plot(lags, asym_df["ci_95"].values, color="#333333", linestyle="--", linewidth=1.0, label="95% Bounds (±1.96/√N)", zorder=4)
    ax2.plot(lags, -asym_df["ci_95"].values, color="#333333", linestyle="--", linewidth=1.0, zorder=4)
    ax2.axhline(0.0, color="#222222", linewidth=0.9, zorder=2)
    ax2.set_title("Asymmetric Transmission: Rate Hikes vs. Rate Cuts (Core CPI)", pad=10, fontsize=11.5)
    ax2.set_xlabel("Forward Lag k (Months after Policy Rate Change)")
    ax2.set_ylabel("Pearson Cross-Correlation (r)")
    ax2.set_xticks(range(0, max_lag + 1, 2))
    ax2.legend(loc="upper right")

    fig.suptitle(
        f"Structural Econometric Diagnostics: VAR Impulse Response & Policy Asymmetry ({df.index.min().year}–{df.index.max().year})",
        fontsize=13.5,
        fontweight="bold",
        y=0.99,
    )
    plt.tight_layout(rect=[0, 0.02, 1, 0.94])
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=300)
    plt.close(fig)
    return output_path, irf_df, asym_df


def generate_all_figures(
    csv_path: Path = Path("data/processed/rbi_cpi_repo_merged_2015_2026.csv"),
    figures_dir: Path = Path("figures"),
    max_lag: int = 24,
) -> Tuple[Path, Path, Path, Path]:
    """Load processed dataset and render all four 300-DPI PNG charts."""
    df = pd.read_csv(csv_path, parse_dates=["Date"], index_col="Date")
    p1 = plot_regime_timeline(df, figures_dir / "01_regime_timeline.png")
    p2 = plot_headline_vs_core(df, figures_dir / "02_headline_vs_core.png")
    p3, _, _ = plot_transmission_lag(df, figures_dir / "03_transmission_lag.png", max_lag=max_lag)
    p4, _, _ = plot_econometric_diagnostics(df, figures_dir / "04_econometric_diagnostics.png", max_lag=max_lag)
    return p1, p2, p3, p4


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate RBI/CPI econometric figures.")
    parser.add_argument(
        "--csv-path",
        type=Path,
        default=Path("data/processed/rbi_cpi_repo_merged_2015_2026.csv"),
        help="Path to processed merged CSV.",
    )
    parser.add_argument("--figures-dir", type=Path, default=Path("figures"), help="Output directory for PNG charts.")
    parser.add_argument("--max-lag", type=int, default=24, help="Maximum lag horizon in months.")
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    paths = generate_all_figures(
        csv_path=args.csv_path,
        figures_dir=args.figures_dir,
        max_lag=args.max_lag,
    )
    for p in paths:
        print(f"Saved: {p}")
