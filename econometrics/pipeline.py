"""End-to-end ETL pipeline for Indian CPI, Repo Rate, IIP, Money Market & External Controls."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from scipy.sparse.linalg import spsolve

from econometrics.mospi_ingest import MONTH_NAME_TO_NUM, fetch_mospi_iip
from econometrics.rbi_fred_ingest import (
    fy_month_to_month_end as _fy_month_to_month_end,
    load_macro_controls,
    parse_rbi_cpi_excel,
    parse_rbi_repo_rate as load_and_clean_repo_rate,
)

WEIGHT_FOOD_2012, WEIGHT_FUEL_2012, WEIGHT_CORE_2012 = 0.4586, 0.0684, 0.4730
WEIGHT_FOOD_2024, WEIGHT_CORE_2024, WEIGHT_ELEC_FUEL_2024, WEIGHT_TRANSP_FUEL_2024 = 0.3675, 0.5304, 0.05182, 0.05023


def hp_filter_cycle(series: pd.Series, lamb: float = 14400.0) -> pd.Series:
    y = series.to_numpy(dtype=float)
    n = len(y)
    if n < 4:
        return pd.Series(np.zeros(n), index=series.index, name=f"{series.name}_cycle")
    D = sparse.spdiags(np.array([[1.0] * n, [-2.0] * n, [1.0] * n]), [0, 1, 2], n - 2, n).tocsc()
    trend = spsolve(sparse.eye(n, format="csc") + lamb * (D.T @ D), y)
    return pd.Series(y - trend, index=series.index, name=f"{series.name}_cycle")


def _read_mospi_cpi_csv(path: Path, group_col: str = "group") -> pd.DataFrame:
    df = pd.read_csv(path)
    m_num = df["month"].str.strip().str.lower().map(MONTH_NAME_TO_NUM)
    df["Date"] = pd.to_datetime(df["year"].astype(str) + "-" + m_num.astype(str).str.zfill(2) + "-01") + pd.offsets.MonthEnd(0)
    col = df[group_col].fillna(df["division"]) if "division" in df.columns else df[group_col]
    df["_key"] = col
    df["index"] = pd.to_numeric(df["index"], errors="raise")
    return df.pivot_table(index="Date", columns="_key", values="index", aggfunc="first").sort_index()


def load_and_clean_cpi(raw_dir: Path) -> pd.DataFrame:
    rbi_df = parse_rbi_cpi_excel(raw_dir / "Consumer Price Index - Monthly.xlsx")
    piv12 = _read_mospi_cpi_csv(raw_dir / "mospi_cpi_combined_base2012_2013_2025.csv").rename(
        columns={"General": "Headline_Index", "Food and Beverages": "Food_Index", "Fuel and Light": "Fuel_Index"}
    )
    ov = piv12.index.intersection(rbi_df.dropna(subset=["headline_2012"]).index)
    if (piv12.loc[ov, "Headline_Index"] - rbi_df.loc[ov, "headline_2012"]).abs().max() > 0.05:
        raise ValueError("Base-2012 overlap mismatch between MoSPI and RBI Excel")

    piv12["Core_Index"] = (piv12["Headline_Index"] - WEIGHT_FOOD_2012 * piv12["Food_Index"] - WEIGHT_FUEL_2012 * piv12["Fuel_Index"]) / WEIGHT_CORE_2012
    piv12["CPI_Base_Year"] = 2012
    for col in ("Headline", "Food", "Fuel", "Core"):
        piv12[f"{col}_CPI_YoY"] = ((piv12[f"{col}_Index"] / piv12[f"{col}_Index"].shift(12)) - 1.0) * 100.0

    piv24 = _read_mospi_cpi_csv(raw_dir / "mospi_cpi_combined_base2024_2025_2026.csv")
    base24 = pd.DataFrame(index=piv24.index)
    base24["Headline_Index"] = rbi_df["headline_2024"].reindex(base24.index).fillna(piv24["CPI (General)"])
    base24["Food_Index"] = rbi_df["food_2024"].reindex(base24.index).fillna(piv24["Food and beverages"])
    elec, transp = piv24["Electricity, gas and other fuels"], piv24["Operation of personal transport equipment"]
    base24["Fuel_Index"] = (WEIGHT_ELEC_FUEL_2024 * elec + WEIGHT_TRANSP_FUEL_2024 * transp) / (WEIGHT_ELEC_FUEL_2024 + WEIGHT_TRANSP_FUEL_2024)
    core_resid = (base24["Headline_Index"] - WEIGHT_FOOD_2024 * base24["Food_Index"] - WEIGHT_ELEC_FUEL_2024 * elec - WEIGHT_TRANSP_FUEL_2024 * transp) / WEIGHT_CORE_2024
    base24["Core_Index"] = rbi_df["core_2024"].reindex(base24.index).fillna(core_resid)
    base24["CPI_Base_Year"] = 2024
    for col in ("Headline", "Food", "Fuel", "Core"):
        base24[f"{col}_CPI_YoY"] = ((base24[f"{col}_Index"] / base24[f"{col}_Index"].shift(12)) - 1.0) * 100.0

    out = pd.concat([piv12.loc["2014-01-31":"2025-12-31"], base24.loc["2026-01-31":]], axis=0).sort_index()
    out.index.name = "Date"
    return out


def _validate_clean_panel(df: pd.DataFrame, name: str) -> None:
    if df.isna().any().any():
        raise ValueError(f"[{name}] Unexpected NaNs: {df.isna().sum()[df.isna().sum() > 0].to_dict()}")
    if not df.index.is_monotonic_increasing or not (df.index == (df.index + pd.offsets.MonthEnd(0))).all():
        raise ValueError(f"[{name}] Invalid Month-End monotonic index.")


def build_merged_dataset(
    raw_dir: Path = Path("datasets/raw"),
    processed_dir: Path = Path("datasets/processed"),
    start_date: str = "2015-01-31",
) -> pd.DataFrame:
    cpi_df = load_and_clean_cpi(raw_dir)
    repo_df = load_and_clean_repo_rate(raw_dir, end_date=cpi_df.index.max())
    ctrl = load_macro_controls(raw_dir=raw_dir)

    for col in ("Brent_Crude", "USD_INR"):
        yoy_col = "Brent_YoY" if col == "Brent_Crude" else "USD_INR_YoY"
        ctrl[yoy_col] = ((ctrl[col] / ctrl[col].shift(12)) - 1.0) * 100.0
        ctrl[f"d_{yoy_col}"] = ctrl[yoy_col].diff()
    ctrl["d_WACR"], ctrl["d_GSec_10Y"] = ctrl["WACR"].diff(), ctrl["GSec_10Y"].diff()

    pre_start = (pd.Timestamp(start_date) - pd.offsets.MonthEnd(1)).strftime("%Y-%m-%d")
    m = cpi_df.join(repo_df, how="inner").join(ctrl, how="inner").loc[pre_start:].copy()
    m["Real_Repo_Rate"] = m["Repo_Rate"] - m["Headline_CPI_YoY"]
    m["Core_Real_Repo_Rate"] = m["Repo_Rate"] - m["Core_CPI_YoY"]
    m["WACR_Spread"], m["Term_Spread"] = m["WACR"] - m["Repo_Rate"], m["GSec_10Y"] - m["WACR"]
    m["d_Repo"] = m["Repo_Rate"].diff()
    m["d_Repo_Hike"], m["d_Repo_Cut"] = m["d_Repo"].clip(lower=0.0), m["d_Repo"].clip(upper=0.0)
    m["d_CPI_YoY"], m["d_Core_CPI_YoY"] = m["Headline_CPI_YoY"].diff(), m["Core_CPI_YoY"].diff()
    m = m.loc[start_date:].round(4)
    _validate_clean_panel(m, "rbi_cpi_repo_merged")

    processed_dir.mkdir(parents=True, exist_ok=True)
    m.to_csv(processed_dir / "rbi_cpi_repo_merged_2015_2026.csv", date_format="%Y-%m-%d")

    iip = fetch_mospi_iip(cache_path=raw_dir / "mospi_iip_monthly_general.csv")
    iip["d_IIP_Growth_YoY"] = iip["IIP_Growth_YoY"].diff()
    iip["IIP_Output_Gap"] = hp_filter_cycle(100.0 * np.log(iip["IIP_Index"]), lamb=14400.0)
    panel = m.join(iip[["IIP_Index", "IIP_Growth_YoY", "d_IIP_Growth_YoY", "IIP_Output_Gap"]], how="inner").round(4)
    _validate_clean_panel(panel, "rbi_macro_panel")
    panel.to_csv(processed_dir / "rbi_macro_panel_2015_2026.csv", date_format="%Y-%m-%d")
    return m


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=Path, default=Path("datasets/raw"))
    ap.add_argument("--processed-dir", type=Path, default=Path("datasets/processed"))
    ap.add_argument("--start-date", type=str, default="2015-01-31")
    args = ap.parse_args()
    df_out = build_merged_dataset(args.raw_dir, args.processed_dir, args.start_date)
    print(f"Exported {len(df_out)} merged rows ({df_out.index.min().date()} to {df_out.index.max().date()})")
