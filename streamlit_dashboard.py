"""Interactive Streamlit dashboard for RBI Monetary Policy Transmission (2015–2026)."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import pandas as pd
import streamlit as st

from econometrics.models import (
    compute_fevd,
    compute_irf,
    compute_regime_summary,
    estimate_asymmetric_local_projections,
    estimate_local_projections,
    estimate_pass_through,
    estimate_taylor_rule,
    fit_var,
)
from econometrics.plots import compute_cross_correlogram

st.set_page_config(
    page_title="RBI Monetary Transmission (2015–2026)",
    page_icon=":material/analytics:",
    layout="wide",
    initial_sidebar_state="expanded",
)

ESPRESSO = "#181615"
BURNT_ORANGE = "#E85D1A"
DEEP_TEAL = "#0D9488"
AMBER = "#D97706"
CRIMSON = "#B91C1C"
TAUPE = "#68625B"
GRID_LINE = "#E8E1D5"

st.html(
    """
    <style>
    /* Editorial typography & tabular numeric alignment */
    html, body, [class*="css"] {
        font-variant-numeric: tabular-nums;
    }
    .stApp {
        background-color: #F3EFE6;
    }

    /* Editorial Hero Banner */
    .editorial-hero {
        background: linear-gradient(132deg, #181615 0%, #241F1C 52%, #3D2314 82%, #7C3212 100%);
        color: #FAF8F4;
        padding: 1.55rem 1.85rem;
        border-radius: 16px;
        border: 1px solid rgba(255, 255, 255, 0.08);
        box-shadow: 0 10px 28px rgba(24, 22, 21, 0.14);
        margin-bottom: 1.15rem;
        position: relative;
        overflow: hidden;
    }
    .editorial-eyebrow {
        display: inline-flex;
        align-items: center;
        gap: 0.45rem;
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.14em;
        text-transform: uppercase;
        color: #FF7D3B;
        background: rgba(232, 93, 26, 0.14);
        border: 1px solid rgba(232, 93, 26, 0.35);
        border-radius: 999px;
        padding: 0.28rem 0.78rem;
        margin-bottom: 0.75rem;
    }
    .editorial-title {
        font-family: 'Fraunces', Georgia, serif;
        font-size: clamp(1.55rem, 2.3vw, 2.1rem);
        font-weight: 700;
        letter-spacing: -0.02em;
        line-height: 1.15;
        color: #FAF8F4;
        margin: 0 0 0.45rem 0;
    }
    .editorial-sub {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.93rem;
        line-height: 1.5;
        color: #D8D1C7;
        margin: 0;
        max-width: 900px;
    }

    /* Section eyebrow & card headings */
    .section-eyebrow {
        font-size: 0.70rem;
        font-weight: 700;
        letter-spacing: 0.13em;
        text-transform: uppercase;
        color: #C94A0C;
        margin-bottom: 0.15rem;
    }
    .card-title {
        font-family: 'Fraunces', Georgia, serif;
        font-size: 1.08rem;
        font-weight: 600;
        color: #181615;
        letter-spacing: -0.01em;
        margin: 0 0 0.15rem 0;
    }
    .card-caption {
        font-size: 0.82rem;
        color: #68625B;
        margin: 0 0 0.65rem 0;
    }

    /* Elevated Cream KPI Metrics */
    div[data-testid="stMetric"] {
        background-color: #FAF8F4;
        border: 1px solid #E2DBD0;
        border-radius: 14px;
        padding: 0.9rem 1.05rem;
        box-shadow: 0 2px 8px rgba(24, 22, 21, 0.04);
        transition: transform 0.16s ease, box-shadow 0.16s ease, border-color 0.16s ease;
    }
    div[data-testid="stMetric"]:hover {
        transform: translateY(-1px);
        border-color: #D2C7B8;
        box-shadow: 0 6px 16px rgba(24, 22, 21, 0.07);
    }
    div[data-testid="stMetricLabel"] p {
        font-size: 0.74rem !important;
        font-weight: 700 !important;
        letter-spacing: 0.06em;
        text-transform: uppercase;
        color: #68625B !important;
    }
    div[data-testid="stMetricValue"] {
        font-family: 'Fraunces', Georgia, serif !important;
        font-variant-numeric: tabular-nums;
        color: #181615 !important;
        letter-spacing: -0.02em;
    }
    div[data-testid="stMetricDelta"] {
        font-variant-numeric: tabular-nums;
        font-weight: 600;
    }

    /* Elevated bordered containers */
    div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div > .card-title),
    div[data-testid="stVerticalBlock"] > div[style*="border"] {
        background-color: #FAF8F4;
        border-radius: 14px;
    }

    /* Tabs: bold burnt-orange underline & high-contrast active text */
    div[data-testid="stTabs"] [role="tablist"] {
        gap: 0.35rem;
        border-bottom: 1px solid #E2DBD0;
        padding-bottom: 0;
    }
    div[data-testid="stTabs"] button[role="tab"] {
        font-family: 'Plus Jakarta Sans', sans-serif;
        font-size: 0.88rem;
        font-weight: 600;
        color: #68625B;
        padding: 0.65rem 1.05rem;
        border-radius: 8px 8px 0 0;
        transition: color 0.15s ease, background-color 0.15s ease;
    }
    div[data-testid="stTabs"] button[role="tab"]:hover {
        color: #181615;
        background-color: rgba(232, 93, 26, 0.06);
    }
    div[data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
        color: #E85D1A !important;
        font-weight: 700;
        border-bottom: 3px solid #E85D1A !important;
    }

    /* Deep Espresso Sidebar polish */
    section[data-testid="stSidebar"] {
        background-color: #1A1817;
        border-right: 1px solid rgba(255, 255, 255, 0.09);
    }
    section[data-testid="stSidebar"] h1,
    section[data-testid="stSidebar"] h2,
    section[data-testid="stSidebar"] h3 {
        font-family: 'Fraunces', Georgia, serif;
        color: #FAF8F4 !important;
        letter-spacing: -0.01em;
    }
    section[data-testid="stSidebar"] label p {
        color: #E5DFD5 !important;
        font-weight: 600;
        font-size: 0.82rem;
    }
    section[data-testid="stSidebar"] hr {
        border-color: rgba(255, 255, 255, 0.10) !important;
    }
    section[data-testid="stSidebar"] span[data-baseweb="tag"] {
        background-color: #E85D1A !important;
        color: #FFFFFF !important;
        border-radius: 999px !important;
        font-weight: 600;
    }
    section[data-testid="stSidebar"] div[data-baseweb="select"] > div {
        border-radius: 8px !important;
        border-color: rgba(255, 255, 255, 0.14) !important;
    }

    /* Dataframes: crisp tabular alignment & rounded corners */
    div[data-testid="stDataFrame"] {
        border-radius: 10px;
        overflow: hidden;
        font-variant-numeric: tabular-nums;
    }
    </style>
    """
)


def _card_head(eyebrow: str, title: str, caption: str = "") -> None:
    cap_html = f'<p class="card-caption">{caption}</p>' if caption else ""
    st.html(
        f'<div class="section-eyebrow">{eyebrow}</div>'
        f'<h3 class="card-title">{title}</h3>'
        f"{cap_html}"
    )


def _base_echarts(y_name: str = "", x_name: str = "") -> Dict[str, Any]:
    return {
        "backgroundColor": "transparent",
        "textStyle": {"fontFamily": "Plus Jakarta Sans, sans-serif", "color": ESPRESSO},
        "grid": {"top": 44, "right": 18, "bottom": 42 if x_name else 28, "left": 48, "containLabel": True},
        "tooltip": {
            "trigger": "axis",
            "backgroundColor": "#181615",
            "borderColor": "#35302D",
            "textStyle": {"color": "#FAF8F4", "fontSize": 12},
        },
        "legend": {
            "top": 0,
            "left": 0,
            "textStyle": {"color": TAUPE, "fontSize": 11.5},
            "itemWidth": 14,
            "itemHeight": 8,
        },
        "xAxis": {
            "type": "category",
            "name": x_name,
            "nameLocation": "middle",
            "nameGap": 26,
            "nameTextStyle": {"color": TAUPE, "fontSize": 11, "fontWeight": 600},
            "axisLine": {"lineStyle": {"color": "#D4CBBF"}},
            "axisLabel": {"color": TAUPE, "fontSize": 11},
        },
        "yAxis": {
            "type": "value",
            "name": y_name,
            "nameTextStyle": {"color": TAUPE, "fontSize": 11, "fontWeight": 600},
            "axisLabel": {"color": TAUPE, "fontSize": 11},
            "splitLine": {"lineStyle": {"color": GRID_LINE, "type": "dashed"}},
        },
    }


@st.cache_data
def load_data() -> tuple[pd.DataFrame, pd.DataFrame]:
    return (
        pd.read_csv(Path("datasets/processed/rbi_macro_panel_2015_2026.csv"), parse_dates=["Date"], index_col="Date"),
        pd.read_csv(Path("datasets/processed/rbi_cpi_repo_merged_2015_2026.csv"), parse_dates=["Date"], index_col="Date"),
    )


panel_df, merged_df = load_data()

st.html(
    """
    <div class="editorial-hero">
      <div class="editorial-eyebrow">Reserve Bank of India &bull; Flexible Inflation Targeting (2%&ndash;6%)</div>
      <h1 class="editorial-title">Indian Monetary Policy Transmission Explorer (2015&ndash;2026)</h1>
      <p class="editorial-sub">
        Precision macro-econometric workbench examining CPI regime dynamics, Jord&agrave; Local Projections with
        Newey-West HAC bands, a 4-Variable Cholesky SVAR &amp; FEVD, Money-Market Pass-Through, and Inertial Taylor Rule estimates.
      </p>
    </div>
    """
)

regimes = {
    "Full Sample (2015–2026)": (None, None),
    "Pre-COVID (2015–2019)": ("2015-01-31", "2019-12-31"),
    "Post-COVID Supply Shock (2020–2023)": ("2020-01-31", "2023-12-31"),
    "2024–2026 Base-Switch": ("2024-01-31", None),
}

with st.sidebar:
    st.header("Model & Sample Controls")
    regime_name = st.selectbox(
        "Sample Regime",
        list(regimes.keys()),
        help="Restrict estimation to a specific macroeconomic regime or use the full 2015–2026 sample.",
    )
    s_dt, e_dt = regimes[regime_name]
    sub = panel_df.loc[s_dt:e_dt] if (s_dt or e_dt) else panel_df
    merged_sub = merged_df.loc[s_dt:e_dt] if (s_dt or e_dt) else merged_df

    st.divider()
    st.subheader("Local Projections (LP)")
    target = st.selectbox("Response Target", ["Core_CPI_YoY", "Headline_CPI_YoY", "WACR", "GSec_10Y"])
    ctrls = st.multiselect(
        "Lagged Controls (t−1..t−p)",
        ["Core_CPI_YoY", "IIP_Growth_YoY", "Brent_YoY", "USD_INR_YoY", "WACR"],
        default=["Core_CPI_YoY", "IIP_Growth_YoY", "Brent_YoY", "USD_INR_YoY"],
    )
    p_lags = st.slider("Control Lags (p months)", 1, 6, 3)
    horizon = st.slider("Forecast Horizon (H months)", 6, 24, 24)
    shock_bps = st.segmented_control(
        "Policy Repo Shock (bps)",
        [25, 50, 100],
        default=25,
        required=True,
        format_func=lambda b: f"+{b} bps",
    )
    shock_pp = float(shock_bps) / 100.0

    st.divider()
    st.caption(
        f"**Active Window:** `{merged_sub.index.min().strftime('%Y-%m')}` → `{merged_sub.index.max().strftime('%Y-%m')}`\n\n"
        f"{len(merged_sub)} CPI/Repo months · {len(sub)} IIP panel months"
    )

# KPI summary strip
latest = merged_sub.iloc[-1]
breaches_hi = int((merged_sub["Headline_CPI_YoY"] > 6.0).sum())
breaches_lo = int((merged_sub["Headline_CPI_YoY"] < 2.0).sum())

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric(
    "Avg Headline CPI",
    f"{merged_sub['Headline_CPI_YoY'].mean():.2f}%",
    f"Latest {latest['Headline_CPI_YoY']:.2f}%",
)
k2.metric(
    "Avg Core CPI",
    f"{merged_sub['Core_CPI_YoY'].mean():.2f}%",
    f"Latest {latest['Core_CPI_YoY']:.2f}%",
)
k3.metric(
    "Avg Repo Rate",
    f"{merged_sub['Repo_Rate'].mean():.2f}%",
    f"Latest {latest['Repo_Rate']:.2f}%",
)
k4.metric(
    "Avg Real Repo Rate",
    f"{merged_sub['Real_Repo_Rate'].mean():+.2f}%",
    f"Core Real {merged_sub['Core_Real_Repo_Rate'].mean():+.2f}%",
)
k5.metric(
    "FIT Band Breaches",
    f"{breaches_hi} hi · {breaches_lo} lo",
    f"{len(merged_sub)} months",
    delta_color="off",
)

t_overview, t1, t2, t3, t4 = st.tabs([
    "Overview & Regimes",
    "Jordà LP (HAC)",
    "4-Var SVAR & FEVD",
    "Pass-Through & Taylor Rule",
    "Regimes & Data Explorer",
])

with t_overview:
    ov_df = merged_sub.assign(Month=merged_sub.index.strftime("%Y-%m")).reset_index(drop=True)
    col_a, col_b = st.columns(2)
    with col_a:
        with st.container(border=True):
            _card_head("Monetary Stance", f"Headline CPI vs. Policy Repo Rate ({regime_name})", "Shaded 2%–6% RBI statutory FIT tolerance band and 4.0% target")
            spec_reg = {
                **_base_echarts(y_name="%"),
                "tooltip": {"trigger": "axis", "backgroundColor": "#181615", "borderColor": "#35302D", "textStyle": {"color": "#FAF8F4"}, "valueFormatter": "%.2f%%"},
                "dataset": {"source": ov_df[["Month", "Headline_CPI_YoY", "Repo_Rate"]]},
                "series": [
                    {
                        "name": "Headline CPI YoY",
                        "type": "line",
                        "encode": {"x": "Month", "y": "Headline_CPI_YoY"},
                        "showSymbol": False,
                        "lineStyle": {"width": 2.4, "color": BURNT_ORANGE},
                        "itemStyle": {"color": BURNT_ORANGE},
                        "markArea": {
                            "silent": True,
                            "itemStyle": {"color": "rgba(13, 148, 136, 0.10)"},
                            "data": [[{"yAxis": 2.0, "name": "FIT Band (2–6%)"}, {"yAxis": 6.0}]],
                        },
                        "markLine": {
                            "silent": True,
                            "symbol": "none",
                            "lineStyle": {"color": DEEP_TEAL, "type": "dashed", "width": 1.2},
                            "data": [{"yAxis": 4.0, "name": "4% Target"}],
                        },
                    },
                    {
                        "name": "Policy Repo Rate",
                        "type": "line",
                        "step": "end",
                        "encode": {"x": "Month", "y": "Repo_Rate"},
                        "showSymbol": False,
                        "lineStyle": {"width": 2.4, "color": ESPRESSO},
                        "itemStyle": {"color": ESPRESSO},
                    },
                ],
            }
            st.echarts_chart(spec_reg, height=340, alt="Headline CPI YoY versus RBI Policy Repo Rate over the selected regime")

    with col_b:
        with st.container(border=True):
            _card_head("Inflation Decomposition", "Supply Shocks (Food) vs. Core Demand", "Food drives headline volatility while monetary policy targets persistent Core inflation")
            spec_dec = {
                **_base_echarts(y_name="%"),
                "tooltip": {"trigger": "axis", "backgroundColor": "#181615", "borderColor": "#35302D", "textStyle": {"color": "#FAF8F4"}, "valueFormatter": "%.2f%%"},
                "dataset": {"source": ov_df[["Month", "Food_CPI_YoY", "Headline_CPI_YoY", "Core_CPI_YoY"]]},
                "series": [
                    {
                        "name": "Food CPI YoY",
                        "type": "line",
                        "encode": {"x": "Month", "y": "Food_CPI_YoY"},
                        "showSymbol": False,
                        "lineStyle": {"width": 1.6, "type": "dashed", "color": AMBER},
                        "itemStyle": {"color": AMBER},
                    },
                    {
                        "name": "Headline CPI YoY",
                        "type": "line",
                        "encode": {"x": "Month", "y": "Headline_CPI_YoY"},
                        "showSymbol": False,
                        "lineStyle": {"width": 2.1, "color": BURNT_ORANGE},
                        "itemStyle": {"color": BURNT_ORANGE},
                    },
                    {
                        "name": "Core CPI YoY",
                        "type": "line",
                        "encode": {"x": "Month", "y": "Core_CPI_YoY"},
                        "showSymbol": False,
                        "lineStyle": {"width": 2.5, "color": ESPRESSO},
                        "itemStyle": {"color": ESPRESSO},
                        "markArea": {
                            "silent": True,
                            "itemStyle": {"color": "rgba(13, 148, 136, 0.08)"},
                            "data": [[{"yAxis": 2.0}, {"yAxis": 6.0}]],
                        },
                    },
                ],
            }
            st.echarts_chart(spec_dec, height=340, alt="Comparison of Food, Headline, and Core CPI year-over-year inflation")

    col_c, col_d = st.columns(2)
    with col_c:
        with st.container(border=True):
            _card_head("Policy Restrictiveness", "Ex-Post Real Policy Repo Rate", "Repo Rate minus Headline and Core CPI inflation (percentage points)")
            spec_real = {
                **_base_echarts(y_name="pp"),
                "tooltip": {"trigger": "axis", "backgroundColor": "#181615", "borderColor": "#35302D", "textStyle": {"color": "#FAF8F4"}, "valueFormatter": "%.2f"},
                "dataset": {"source": ov_df[["Month", "Real_Repo_Rate", "Core_Real_Repo_Rate"]]},
                "series": [
                    {
                        "name": "Real Rate (Headline)",
                        "type": "line",
                        "encode": {"x": "Month", "y": "Real_Repo_Rate"},
                        "showSymbol": False,
                        "lineStyle": {"width": 2.2, "color": DEEP_TEAL},
                        "itemStyle": {"color": DEEP_TEAL},
                        "areaStyle": {"color": "rgba(13, 148, 136, 0.14)"},
                        "markLine": {"silent": True, "symbol": "none", "lineStyle": {"color": ESPRESSO, "width": 1.1}, "data": [{"yAxis": 0.0}]},
                    },
                    {
                        "name": "Real Rate (Core)",
                        "type": "line",
                        "encode": {"x": "Month", "y": "Core_Real_Repo_Rate"},
                        "showSymbol": False,
                        "lineStyle": {"width": 2.0, "type": "dashed", "color": BURNT_ORANGE},
                        "itemStyle": {"color": BURNT_ORANGE},
                    },
                ],
            }
            st.echarts_chart(spec_real, height=310, alt="Ex-post real policy repo rate measured against Headline and Core CPI")

    with col_d:
        with st.container(border=True):
            _card_head("Transmission Horizon", "Cross-Correlogram (ΔRepo → ΔCore CPI)", "Statistically significant negative lags highlighted in burnt orange (±1.96/√N bounds)")
            if len(merged_sub) > 30:
                ccf_c = compute_cross_correlogram(merged_sub, "d_Repo", "d_Core_CPI_YoY", max_lag=min(24, len(merged_sub) - 6))
                ccf_c["Lag"] = ccf_c["lag_months"].astype(str)
                bar_data = [
                    {
                        "value": None if pd.isna(r.pearson_r) else round(float(r.pearson_r), 4),
                        "itemStyle": {"color": BURNT_ORANGE if r.significant else "#C7BEB1"},
                    }
                    for r in ccf_c.itertuples()
                ]
                ci_bound = round(float(ccf_c["ci_95"].iloc[0]), 4)
                spec_ccf = {
                    **_base_echarts(y_name="Pearson r", x_name="Lag k (Months)"),
                    "legend": {"show": False},
                    "tooltip": {"trigger": "axis", "backgroundColor": "#181615", "borderColor": "#35302D", "textStyle": {"color": "#FAF8F4"}, "valueFormatter": "%.4f"},
                    "xAxis": {**_base_echarts(x_name="Lag k (Months)")["xAxis"], "data": ccf_c["Lag"].tolist()},
                    "series": [
                        {
                            "name": "Pearson r",
                            "type": "bar",
                            "data": bar_data,
                            "barMaxWidth": 18,
                            "markLine": {
                                "silent": True,
                                "symbol": "none",
                                "lineStyle": {"color": ESPRESSO, "type": "dashed", "width": 1.1},
                                "data": [{"yAxis": ci_bound, "name": "+95%"}, {"yAxis": -ci_bound, "name": "-95%"}],
                            },
                        }
                    ],
                }
                st.echarts_chart(spec_ccf, height=310, alt="Cross-correlogram of repo rate changes against future Core CPI changes across lags 0 to 24 months")
            else:
                st.info("Select a sample with more than 30 months to compute the 0–24m cross-correlogram.")

with t1:
    lp = estimate_local_projections(sub, "d_Repo", target, ctrls, horizon, p_lags, shock_pp)
    if lp["beta"].isna().any():
        st.info("Distant forecast horizons are omitted (`NaN`) because the selected regime window is shorter than `horizon + control lags`.")

    c1, c2 = st.columns([1.62, 1.0])
    with c1:
        with st.container(border=True):
            _card_head(
                "Jordà (2005) Local Projections",
                f"{target} Response to +{shock_bps} bps Repo Hike",
                "Shaded 90% and 95% Newey-West HAC confidence fans with strictly lagged macro controls",
            )
            lp_plot = lp.dropna(subset=["beta"]).copy()
            lp_plot["h"] = lp_plot["horizon"].astype(str)
            lp_plot["w95"] = lp_plot["ci95_upper"] - lp_plot["ci95_lower"]
            lp_plot["w90"] = lp_plot["ci90_upper"] - lp_plot["ci90_lower"]
            spec_lp = {
                **_base_echarts(y_name="pp", x_name="Horizon h (Months)"),
                "tooltip": {"trigger": "axis", "backgroundColor": "#181615", "borderColor": "#35302D", "textStyle": {"color": "#FAF8F4"}, "valueFormatter": "%.4f"},
                "dataset": {"source": lp_plot[["h", "ci95_lower", "w95", "ci90_lower", "w90", "beta", "ci90_upper", "ci95_upper"]]},
                "series": [
                    {"name": "95% CI", "type": "line", "stack": "band95", "stackStrategy": "all", "encode": {"x": "h", "y": "ci95_lower"}, "showSymbol": False, "lineStyle": {"width": 0}, "tooltip": {"show": False}},
                    {"name": "95% CI", "type": "line", "stack": "band95", "stackStrategy": "all", "encode": {"x": "h", "y": "w95"}, "showSymbol": False, "lineStyle": {"width": 0}, "areaStyle": {"color": "rgba(232, 93, 26, 0.13)"}, "tooltip": {"show": False}},
                    {"name": "90% CI", "type": "line", "stack": "band90", "stackStrategy": "all", "encode": {"x": "h", "y": "ci90_lower"}, "showSymbol": False, "lineStyle": {"width": 0}, "tooltip": {"show": False}},
                    {"name": "90% CI", "type": "line", "stack": "band90", "stackStrategy": "all", "encode": {"x": "h", "y": "w90"}, "showSymbol": False, "lineStyle": {"width": 0}, "areaStyle": {"color": "rgba(232, 93, 26, 0.24)"}, "tooltip": {"show": False}},
                    {
                        "name": f"+{shock_bps} bps Impulse",
                        "type": "line",
                        "encode": {"x": "h", "y": "beta", "tooltip": ["beta", "ci90_lower", "ci90_upper", "ci95_lower", "ci95_upper"]},
                        "symbolSize": 6,
                        "lineStyle": {"width": 2.6, "color": BURNT_ORANGE},
                        "itemStyle": {"color": BURNT_ORANGE},
                        "markLine": {"silent": True, "symbol": "none", "lineStyle": {"color": ESPRESSO, "width": 1.1}, "data": [{"yAxis": 0.0}]},
                    },
                ],
            }
            st.echarts_chart(spec_lp, height=365, alt=f"Jorda local projection impulse response of {target} to a +{shock_bps} bps policy repo hike")

    with c2:
        with st.container(border=True):
            _card_head("HAC Inference", "Key Horizon Estimates", "Newey-West heteroskedasticity & autocorrelation consistent SEs")
            lp_tbl = lp[lp["horizon"].isin([0, 3, 6, 10, 12, 14, 18, 24])][
                ["horizon", "beta", "se_hac", "p_value", "n_obs", "significant_95"]
            ]
            st.dataframe(
                lp_tbl,
                width="stretch",
                hide_index=True,
                height=365,
                alt=f"Local projection point estimates, HAC standard errors, and p-values for {target}",
                column_config={
                    "horizon": st.column_config.NumberColumn("h", format="%d m"),
                    "beta": st.column_config.NumberColumn("Response (pp)", format="%.4f"),
                    "se_hac": st.column_config.NumberColumn("HAC SE", format="%.4f"),
                    "p_value": st.column_config.NumberColumn("p-value", format="%.4f"),
                    "n_obs": st.column_config.NumberColumn("N", format="%d"),
                    "significant_95": st.column_config.CheckboxColumn("Sig 95%"),
                },
            )

    if len(sub) >= 40:
        with st.container(border=True):
            _card_head("Policy Asymmetry", f"Rate Hikes vs. Rate Cuts ({target})", "Comparing tightening hikes (+bps) against easing magnitude (−bps)")
            asym = estimate_asymmetric_local_projections(sub, target, ctrls, horizon, p_lags, shock_pp).dropna(subset=["irf_hike"])
            asym["h"] = asym["horizon"].astype(str)
            spec_asym = {
                **_base_echarts(y_name="pp", x_name="Horizon h (Months)"),
                "tooltip": {"trigger": "axis", "backgroundColor": "#181615", "borderColor": "#35302D", "textStyle": {"color": "#FAF8F4"}, "valueFormatter": "%.4f"},
                "dataset": {"source": asym[["h", "irf_hike", "irf_cut_mag"]]},
                "series": [
                    {
                        "name": f"Rate Hikes (+{shock_bps} bps)",
                        "type": "line",
                        "encode": {"x": "h", "y": "irf_hike"},
                        "symbolSize": 5,
                        "lineStyle": {"width": 2.4, "color": BURNT_ORANGE},
                        "itemStyle": {"color": BURNT_ORANGE},
                        "markLine": {"silent": True, "symbol": "none", "lineStyle": {"color": ESPRESSO, "width": 1.0}, "data": [{"yAxis": 0.0}]},
                    },
                    {
                        "name": f"Rate Cuts ({shock_bps} bps mag.)",
                        "type": "line",
                        "encode": {"x": "h", "y": "irf_cut_mag"},
                        "symbolSize": 5,
                        "lineStyle": {"width": 2.2, "type": "dashed", "color": DEEP_TEAL},
                        "itemStyle": {"color": DEEP_TEAL},
                    },
                ],
            }
            st.echarts_chart(spec_asym, height=320, alt=f"Asymmetric local projections comparing rate hikes versus cuts on {target}")
    else:
        st.info("Asymmetric Local Projections require at least 40 monthly observations in the active regime.")

with t2:
    if len(sub) < 36:
        st.warning("Need at least 36 monthly observations to estimate the 4-variable SVAR.")
    else:
        svar = fit_var(sub, ("IIP_Growth_YoY", "Core_CPI_YoY", "Brent_YoY", "Repo_Rate"), max_lags=6, ic="aic")
        irf = compute_irf(svar, "Repo_Rate", "Core_CPI_YoY", horizon, shock_pp, n_boot=200)
        fevd = compute_fevd(svar, "Core_CPI_YoY", horizon)
        c1, c2 = st.columns(2)
        with c1:
            with st.container(border=True):
                _card_head("Structural VAR", f"SVAR({svar.lags}) Cholesky IRF (+{shock_bps} bps Repo → Core CPI)", "Policy Repo ordered last; 95% residual bootstrap confidence fan")
                irf_plot = irf.assign(h=irf["horizon"].astype(str), w_ci=irf["ci_upper"] - irf["ci_lower"])
                spec_irf = {
                    **_base_echarts(y_name="pp", x_name="Horizon (Months)"),
                    "tooltip": {"trigger": "axis", "backgroundColor": "#181615", "borderColor": "#35302D", "textStyle": {"color": "#FAF8F4"}, "valueFormatter": "%.4f"},
                    "dataset": {"source": irf_plot[["h", "ci_lower", "w_ci", "irf", "ci_upper"]]},
                    "series": [
                        {"name": "95% Boot CI", "type": "line", "stack": "svar_ci", "stackStrategy": "all", "encode": {"x": "h", "y": "ci_lower"}, "showSymbol": False, "lineStyle": {"width": 0}, "tooltip": {"show": False}},
                        {"name": "95% Boot CI", "type": "line", "stack": "svar_ci", "stackStrategy": "all", "encode": {"x": "h", "y": "w_ci"}, "showSymbol": False, "lineStyle": {"width": 0}, "areaStyle": {"color": "rgba(24, 22, 21, 0.13)"}, "tooltip": {"show": False}},
                        {
                            "name": f"SVAR({svar.lags}) IRF",
                            "type": "line",
                            "encode": {"x": "h", "y": "irf", "tooltip": ["irf", "ci_lower", "ci_upper"]},
                            "symbolSize": 5,
                            "lineStyle": {"width": 2.5, "color": BURNT_ORANGE},
                            "itemStyle": {"color": BURNT_ORANGE},
                            "markLine": {"silent": True, "symbol": "none", "lineStyle": {"color": ESPRESSO, "width": 1.0}, "data": [{"yAxis": 0.0}]},
                        },
                    ],
                }
                st.echarts_chart(spec_irf, height=345, alt=f"4-variable SVAR({svar.lags}) Cholesky impulse response of Core CPI to a +{shock_bps} bps Repo hike")

        with c2:
            with st.container(border=True):
                _card_head("Variance Attribution", "Core CPI Forecast Error Variance Decomposition", "Share of Core CPI forecast uncertainty explained by each structural shock (%)")
                fevd_plot = fevd.assign(h=fevd["horizon"].astype(str))
                spec_fevd = {
                    **_base_echarts(y_name="Share (%)", x_name="Horizon (Months)"),
                    "tooltip": {"trigger": "axis", "backgroundColor": "#181615", "borderColor": "#35302D", "textStyle": {"color": "#FAF8F4"}, "valueFormatter": "%.2f%%"},
                    "yAxis": {**_base_echarts(y_name="Share (%)")["yAxis"], "min": 0, "max": 100},
                    "dataset": {"source": fevd_plot[["h", "Core_CPI_YoY", "IIP_Growth_YoY", "Brent_YoY", "Repo_Rate"]]},
                    "series": [
                        {"name": "Core CPI (Own)", "type": "line", "stack": "fevd", "areaStyle": {"opacity": 0.88}, "showSymbol": False, "lineStyle": {"width": 0.8}, "itemStyle": {"color": "#CFC7BA"}, "encode": {"x": "h", "y": "Core_CPI_YoY"}},
                        {"name": "IIP Growth", "type": "line", "stack": "fevd", "areaStyle": {"opacity": 0.88}, "showSymbol": False, "lineStyle": {"width": 0.8}, "itemStyle": {"color": DEEP_TEAL}, "encode": {"x": "h", "y": "IIP_Growth_YoY"}},
                        {"name": "Brent Crude", "type": "line", "stack": "fevd", "areaStyle": {"opacity": 0.88}, "showSymbol": False, "lineStyle": {"width": 0.8}, "itemStyle": {"color": AMBER}, "encode": {"x": "h", "y": "Brent_YoY"}},
                        {"name": "Policy Repo", "type": "line", "stack": "fevd", "areaStyle": {"opacity": 0.92}, "showSymbol": False, "lineStyle": {"width": 1.0}, "itemStyle": {"color": BURNT_ORANGE}, "encode": {"x": "h", "y": "Repo_Rate"}},
                    ],
                }
                st.echarts_chart(spec_fevd, height=345, alt="Stacked forecast error variance decomposition of Core CPI across horizons")

        with st.container(border=True):
            _card_head("FEVD Snapshot", "Share of Core CPI Forecast Error Variance Explained (%)", "Key horizons from impact (h=1) to two-year transmission (h=24)")
            fevd_snaps = [h for h in (1, 6, 12, 18, 24) if h <= horizon]
            st.dataframe(
                fevd[fevd["horizon"].isin(fevd_snaps)],
                width="stretch",
                hide_index=True,
                alt="Core CPI forecast error variance decomposition table at key horizons",
                column_config={
                    "horizon": st.column_config.NumberColumn("Horizon", format="%d m"),
                    "IIP_Growth_YoY": st.column_config.NumberColumn("IIP Growth (%)", format="%.2f%%"),
                    "Core_CPI_YoY": st.column_config.NumberColumn("Core CPI (%)", format="%.2f%%"),
                    "Brent_YoY": st.column_config.NumberColumn("Brent Crude (%)", format="%.2f%%"),
                    "Repo_Rate": st.column_config.NumberColumn("Policy Repo (%)", format="%.2f%%"),
                },
            )

with t3:
    pt_df = estimate_pass_through(panel_df)
    c_pt1, c_pt2 = st.columns([1.15, 1.35])
    with c_pt1:
        with st.container(border=True):
            _card_head("Transmission Chain", "Two-Stage Pass-Through (+100 bps Repo Shock)", "Overnight WACR & 10Y G-Sec yield adjust rapidly; Core CPI responds at 12–18m")
            pt_wide = pt_df.pivot(index="horizon_months", columns="target", values="pass_through_per_100bps").reset_index()
            pt_wide["h"] = pt_wide["horizon_months"].astype(str)
            spec_pt = {
                **_base_echarts(y_name="pp", x_name="Horizon (Months)"),
                "tooltip": {"trigger": "axis", "backgroundColor": "#181615", "borderColor": "#35302D", "textStyle": {"color": "#FAF8F4"}, "valueFormatter": "%.3f"},
                "dataset": {"source": pt_wide[["h", "WACR", "GSec_10Y", "Core_CPI_YoY"]]},
                "series": [
                    {
                        "name": "Stage 1: WACR",
                        "type": "line",
                        "encode": {"x": "h", "y": "WACR"},
                        "symbolSize": 6,
                        "lineStyle": {"width": 2.4, "color": ESPRESSO},
                        "itemStyle": {"color": ESPRESSO},
                        "markLine": {
                            "silent": True,
                            "symbol": "none",
                            "lineStyle": {"color": TAUPE, "type": "dotted", "width": 1.2},
                            "data": [{"yAxis": 1.0, "name": "1:1"}, {"yAxis": 0.0, "name": "Zero"}],
                        },
                    },
                    {"name": "Stage 1b: 10Y G-Sec", "type": "line", "encode": {"x": "h", "y": "GSec_10Y"}, "symbolSize": 6, "lineStyle": {"width": 2.2, "color": DEEP_TEAL}, "itemStyle": {"color": DEEP_TEAL}},
                    {"name": "Stage 2: Core CPI YoY", "type": "line", "encode": {"x": "h", "y": "Core_CPI_YoY"}, "symbolSize": 6, "lineStyle": {"width": 2.5, "color": BURNT_ORANGE}, "itemStyle": {"color": BURNT_ORANGE}},
                ],
            }
            st.echarts_chart(spec_pt, height=370, alt="Two-stage pass-through from a +100 bps Repo shock to WACR, 10Y G-Sec yield, and Core CPI")

    with c_pt2:
        with st.container(border=True):
            _card_head("Pass-Through Estimates", "Money Market, Sovereign Yield & Real Economy (+100 bps)", "Direct Local Projection coefficients with Newey-West HAC standard errors")
            st.dataframe(
                pt_df,
                width="stretch",
                hide_index=True,
                height=370,
                alt="Two-stage monetary pass-through table for WACR, 10Y G-Sec yield, and Core CPI",
                column_config={
                    "stage": st.column_config.TextColumn("Stage"),
                    "target": st.column_config.TextColumn("Target"),
                    "horizon_months": st.column_config.NumberColumn("h", format="%d m"),
                    "pass_through_per_100bps": st.column_config.NumberColumn("Response", format="%.4f"),
                    "se_hac": st.column_config.NumberColumn("HAC SE", format="%.4f"),
                    "p_value": st.column_config.NumberColumn("p-value", format="%.4f"),
                    "significant_90": st.column_config.CheckboxColumn("Sig 90%"),
                },
            )

    with st.container(border=True):
        _card_head("Policy Reaction Function", "Inertial Taylor Rule Estimates (4.0% FIT Target)", "Estimated with HP-filtered IIP output gap and Newey-West HAC covariance")
        taylor_df = estimate_taylor_rule(panel_df)
        st.dataframe(
            taylor_df,
            width="stretch",
            hide_index=True,
            alt="Inertial Taylor rule estimation across full sample, pre-FIT, and post-FIT MPC eras",
            column_config={
                "sample": st.column_config.TextColumn("Sample Window"),
                "inflation_measure": st.column_config.TextColumn("Inflation Gauge"),
                "n_obs": st.column_config.NumberColumn("N", format="%d"),
                "rho_smoothing": st.column_config.NumberColumn("Smoothing (ρ)", format="%.4f"),
                "beta_infl_gap": st.column_config.NumberColumn("β_π", format="%.4f"),
                "phi_pi_long_run": st.column_config.NumberColumn("Long-Run φ_π", format="%.4f"),
                "se_phi_pi": st.column_config.NumberColumn("SE(φ_π)", format="%.4f"),
                "p_val_phi_pi_gt_1": st.column_config.NumberColumn("p(φ_π > 1)", format="%.4f"),
                "taylor_principle_holds": st.column_config.CheckboxColumn("Taylor Principle"),
                "phi_y_output_gap": st.column_config.NumberColumn("φ_y", format="%.4f"),
                "r_squared": st.column_config.NumberColumn("R²", format="%.4f"),
            },
        )
        st.caption("When smoothing ρ ≥ 0.995 (near unit root in the policy rate), the long-run multiplier φ_π = β_π / (1 − ρ) is suppressed (NaN) to avoid an explosive denominator.")

with t4:
    with st.container(border=True):
        _card_head("Regime Breakdown", "Macro-Economic Regime Summary (2015–2026)", "Inflation averages, food volatility, real policy stance, and >6% FIT breaches across policy eras")
        reg_df = compute_regime_summary(merged_df)
        st.dataframe(
            reg_df,
            width="stretch",
            hide_index=True,
            alt="Summary statistics across four RBI monetary policy and inflation regimes from 2015 to 2026",
            column_config={
                "regime": st.column_config.TextColumn("Regime"),
                "months": st.column_config.NumberColumn("Months", format="%d"),
                "headline_mean": st.column_config.NumberColumn("Headline Mean", format="%.2f%%"),
                "core_mean": st.column_config.NumberColumn("Core Mean", format="%.2f%%"),
                "food_std": st.column_config.NumberColumn("Food Std", format="%.2f pp"),
                "repo_mean": st.column_config.NumberColumn("Repo Mean", format="%.2f%%"),
                "real_repo_mean": st.column_config.NumberColumn("Real Repo Mean", format="%.2f%%"),
                "breaches_gt6": st.column_config.NumberColumn(">6% Breaches", format="%d"),
            },
        )

    with st.container(border=True):
        col_dl1, col_dl2 = st.columns([3.2, 1.0], vertical_alignment="center")
        with col_dl1:
            _card_head("Panel Data Explorer", f"Monthly Macro Panel — {regime_name}", "Latest 12 observations from the active sample window")
        with col_dl2:
            st.download_button(
                "Download Regime CSV",
                data=sub.to_csv().encode("utf-8"),
                file_name="rbi_macro_panel_subset.csv",
                mime="text/csv",
                type="primary",
                icon=":material/download:",
                width="stretch",
            )
        st.dataframe(
            sub.tail(12).round(3),
            width="stretch",
            alt=f"Latest 12 monthly observations of the macro panel for {regime_name}",
        )
