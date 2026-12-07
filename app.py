"""Interactive Streamlit dashboard for RBI Monetary Policy Transmission (2015–2026)."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.econometrics import (
    compute_fevd,
    compute_irf,
    compute_regime_summary,
    estimate_asymmetric_local_projections,
    estimate_local_projections,
    estimate_pass_through,
    estimate_taylor_rule,
    fit_var,
)

st.set_page_config(page_title="RBI Monetary Transmission", layout="wide")


@st.cache_data
def load_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    return (
        pd.read_csv(Path("data/processed/rbi_macro_panel_2015_2026.csv"), parse_dates=["Date"], index_col="Date"),
        pd.read_csv(Path("data/processed/rbi_cpi_repo_merged_2015_2026.csv"), parse_dates=["Date"], index_col="Date"),
    )


panel_df, merged_df = load_data()
st.title("Indian Monetary Policy Transmission Explorer (2015–2026)")

regimes = {
    "Full Sample (2015–2026)": (None, None),
    "Pre-COVID (2015–2019)": ("2015-01-31", "2019-12-31"),
    "Post-COVID Supply Shock (2020–2023)": ("2020-01-31", "2023-12-31"),
    "2024–2026 Base-Switch": ("2024-01-31", None),
}
s_dt, e_dt = regimes[st.sidebar.selectbox("Regime", list(regimes.keys()))]
sub = panel_df.loc[s_dt:e_dt] if (s_dt or e_dt) else panel_df
target = st.sidebar.selectbox("LP Target", ["Core_CPI_YoY", "Headline_CPI_YoY", "WACR", "GSec_10Y"])
ctrls = st.sidebar.multiselect("Controls", ["Core_CPI_YoY", "IIP_Growth_YoY", "Brent_YoY", "USD_INR_YoY", "WACR"], default=["Core_CPI_YoY", "IIP_Growth_YoY", "Brent_YoY", "USD_INR_YoY"])
p_lags = st.sidebar.slider("Control Lags (p)", 1, 6, 3)
horizon = st.sidebar.slider("Horizon (H months)", 6, 24, 24)
shock_bps = st.sidebar.selectbox("Repo Shock (bps)", [25, 50, 100])
shock_pp = shock_bps / 100.0

t1, t2, t3, t4 = st.tabs(["Jordà LP (HAC)", "4-Var SVAR & FEVD", "Pass-Through & Taylor Rule", "Regimes"])

with t1:
    lp = estimate_local_projections(sub, "d_Repo", target, ctrls, horizon, p_lags, shock_pp)
    c1, c2 = st.columns([1.6, 1.0])
    with c1:
        fig, ax = plt.subplots(figsize=(8.5, 4.2))
        ax.fill_between(lp["horizon"], lp["ci95_lower"], lp["ci95_upper"], color="#2E86AB", alpha=0.18, label="95% HAC")
        ax.fill_between(lp["horizon"], lp["ci90_lower"], lp["ci90_upper"], color="#2E86AB", alpha=0.33, label="90% HAC")
        ax.plot(lp["horizon"], lp["beta"], color="#1B365D", lw=2.2, marker="o", ms=4, label=f"+{shock_bps} bps")
        ax.axhline(0.0, color="#222222", lw=0.9)
        ax.grid(True, ls="--", alpha=0.5)
        ax.legend(loc="lower left")
        st.pyplot(fig)
        plt.close(fig)
    with c2:
        st.dataframe(lp[lp["horizon"].isin([0, 3, 6, 10, 12, 14, 18, 24])][["horizon", "beta", "se_hac", "p_value", "significant_95"]].round(4), use_container_width=True, hide_index=True)

    if len(sub) >= 40:
        asym = estimate_asymmetric_local_projections(sub, target, ctrls, horizon, p_lags, shock_pp)
        fig2, ax2 = plt.subplots(figsize=(9.5, 3.6))
        ax2.plot(asym["horizon"], asym["irf_hike"], color="#C0392B", lw=2.0, marker="o", ms=3.5, label="Hikes")
        ax2.plot(asym["horizon"], asym["irf_cut_mag"], color="#2E86AB", lw=2.0, ls="--", marker="s", ms=3.5, label="Cuts (mag.)")
        ax2.axhline(0.0, color="#222222", lw=0.9)
        ax2.grid(True, ls="--", alpha=0.5)
        ax2.legend()
        st.pyplot(fig2)
        plt.close(fig2)

with t2:
    if len(sub) < 36:
        st.warning("Need >= 36 months for 4-variable SVAR.")
    else:
        svar = fit_var(sub, ("IIP_Growth_YoY", "Core_CPI_YoY", "Brent_YoY", "Repo_Rate"), max_lags=6, ic="aic")
        irf = compute_irf(svar, "Repo_Rate", "Core_CPI_YoY", horizon, shock_pp, n_boot=200)
        fevd = compute_fevd(svar, "Core_CPI_YoY", horizon)
        c1, c2 = st.columns(2)
        with c1:
            fig_i, ax_i = plt.subplots(figsize=(7.0, 4.0))
            ax_i.fill_between(irf["horizon"], irf["ci_lower"], irf["ci_upper"], color="#2E86AB", alpha=0.22, label="95% Boot CI")
            ax_i.plot(irf["horizon"], irf["irf"], color="#1B365D", lw=2.0, marker="o", ms=3.5, label=f"SVAR({svar.lags})")
            ax_i.axhline(0.0, color="#222222", lw=0.9)
            ax_i.grid(True, ls="--", alpha=0.5)
            ax_i.legend()
            st.pyplot(fig_i)
            plt.close(fig_i)
        with c2:
            fig_f, ax_f = plt.subplots(figsize=(7.0, 4.0))
            ax_f.stackplot(fevd["horizon"], fevd["Core_CPI_YoY"], fevd["IIP_Growth_YoY"], fevd["Brent_YoY"], fevd["Repo_Rate"], labels=["Core CPI", "IIP", "Brent", "Repo"], colors=["#BDC3C7", "#5DADE2", "#E67E22", "#C0392B"], alpha=0.85)
            ax_f.set_ylim(0, 100)
            ax_f.legend(loc="lower left")
            st.pyplot(fig_f)
            plt.close(fig_f)

with t3:
    st.dataframe(estimate_pass_through(panel_df), use_container_width=True, hide_index=True)
    st.dataframe(estimate_taylor_rule(panel_df), use_container_width=True, hide_index=True)

with t4:
    st.dataframe(compute_regime_summary(merged_df), use_container_width=True, hide_index=True)
    st.dataframe(panel_df.tail(12).round(3), use_container_width=True)
