"""
Data Engineering Pipeline for Indian Inflation & RBI Repo Rate Explorer (2015–2026).

This module cleans, validates, aligns, and merges:
1. Monthly All-India Combined CPI indices (Headline, Food & Beverages, Fuel & Light,
   and Core CPI) from RBI DBIE Table 163 (`Consumer Price Index - Monthly.xlsx`)
   supplemented by the official MoSPI eSankhyiki Base-2012 & Base-2024 series
   (`mospi_cpi_combined_base2012_2013_2025.csv`, `mospi_cpi_combined_base2024_2025_2026.csv`)
   to bridge the 2015–2024 gap omitted in RBI DBIE's default 2-year table export.
2. Irregular MPC Policy Repo Rate announcements from RBI DBIE
   (`Major Monetary Policy Rates and Reserve Requirements ...xlsx`).

Economic rationale for key transformations:
- Year-over-Year (YoY) % inflation computed strictly within each base year
  (`2012=100` through Dec 2025, `2024=100` for Jan–Oct 2026) eliminates seasonal
  monthly noise (e.g., monsoon vegetable spikes) and prevents artificial index-level
  jumps across the 2024 base-year revision.
- Forward-filling daily Repo Rate values between MPC effective dates reflects the
  active monetary policy stance prevailing on every calendar day, so resampling to
  month-end captures the exact rate in effect at the close of each CPI month.
- First-differencing (`d_Repo`, `d_CPI_YoY`) removes unit-root non-stationarity in
  levels before running lead-lag cross-correlations, preventing spurious correlation.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
import openpyxl
import pandas as pd

# Official MoSPI / RBI Base 2012=100 Combined CPI basket weights
WEIGHT_FOOD_2012: float = 0.4586
WEIGHT_FUEL_2012: float = 0.0684
WEIGHT_CORE_2012: float = 0.4730

# Official RBI / MoSPI Base 2024=100 Combined CPI basket weights
# (Core excludes Food & Beverages and Fuel: electricity/gas + personal transport fuel)
WEIGHT_FOOD_2024: float = 0.3675
WEIGHT_CORE_2024: float = 0.5304
WEIGHT_ELEC_FUEL_2024: float = 0.05182
WEIGHT_TRANSP_FUEL_2024: float = 0.05023

MONTH_NAME_TO_NUM: Dict[str, int] = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}

FY_MONTH_COLS: Tuple[str, ...] = (
    "Apr", "May", "Jun", "Jul", "Aug", "Sep",
    "Oct", "Nov", "Dec", "Jan", "Feb", "Mar",
)


def _fy_month_to_month_end(fy_label: str, month_abbr: str) -> pd.Timestamp:
    """Convert Indian financial-year label (e.g., '2024-25') and month to Month-End."""
    start_year = int(str(fy_label).strip()[:4])
    month_map = {
        "Apr": 4, "May": 5, "Jun": 6, "Jul": 7, "Aug": 8, "Sep": 9,
        "Oct": 10, "Nov": 11, "Dec": 12, "Jan": 1, "Feb": 2, "Mar": 3,
    }
    m = month_map[month_abbr]
    cal_year = start_year if m >= 4 else start_year + 1
    return pd.Timestamp(year=cal_year, month=m, day=1) + pd.offsets.MonthEnd(0)


def parse_rbi_cpi_excel(xlsx_path: Path) -> pd.DataFrame:
    """
    Parse Combined CPI sub-tables from RBI DBIE `Consumer Price Index - Monthly.xlsx`.

    Strips multi-row RBI metadata headers, column-number rows, and trailing Notes/Sources
    footnotes from the `CPI- Current Series` sheet, returning tidy Month-End rows for:
    - Combined General Index (Base 2012=100 and Base 2024=100)
    - Combined Food & Beverages (Base 2012=100 and Base 2024=100)
    - Combined Core excluding Food and Fuel (Base 2024=100)
    """
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb["CPI- Current Series"]

    # Map exact sub-table header row keywords to canonical series names & base years
    target_blocks = [
        ("CPI: Combined: All India General Index", "(Base: CPI-2012", "headline_2012"),
        ("CPI: Combined: All India General Index", "(Base: CPI-2024", "headline_2024"),
        ("CPI Combined: All India Food and beverages", "(Base: CPI-2012", "food_2012"),
        ("CPI Combined: All India Food and beverages", "(Base: CPI-2024", "food_2024"),
        ("CPI Combined: Core: CPI excluding Food and Fuel", "(Base: CPI-2024", "core_2024"),
    ]

    records: Dict[pd.Timestamp, Dict[str, float]] = {}
    row_idx = 1
    while row_idx <= ws.max_row:
        col_b = str(ws.cell(row_idx, 2).value or "").strip()
        row_text = " ".join(
            str(ws.cell(row_idx, c).value or "").strip() for c in range(1, 15)
        )
        # Stop at trailing RBI footnotes
        if col_b.startswith("Notes :") or col_b.startswith("Sources :"):
            break

        matched_key: Optional[str] = None
        for title_pat, base_pat, key in target_blocks:
            if title_pat in col_b and base_pat in row_text:
                matched_key = key
                break

        if matched_key is not None:
            # Advance past metadata/header/column-number rows until we hit FY data rows
            r = row_idx + 1
            while r <= ws.max_row:
                fy_val = str(ws.cell(r, 2).value or "").strip()
                if fy_val == "" and r > row_idx + 4:
                    break
                if len(fy_val) >= 7 and fy_val[4] == "-" and fy_val[:4].isdigit():
                    for i, m_abbr in enumerate(FY_MONTH_COLS):
                        raw_val = ws.cell(r, 3 + i).value
                        if isinstance(raw_val, (int, float)):
                            dt = _fy_month_to_month_end(fy_val, m_abbr)
                            records.setdefault(dt, {})[matched_key] = float(raw_val)
                elif "CPI" in fy_val or "Notes" in fy_val:
                    break
                r += 1
            row_idx = r
        else:
            row_idx += 1

    wb.close()
    df = pd.DataFrame.from_dict(records, orient="index").sort_index()
    df.index.name = "Date"
    return df


def load_and_clean_cpi(raw_dir: Path) -> pd.DataFrame:
    """
    Build continuous monthly Combined CPI (2013-01 to 2026-10) and compute YoY % inflation.

    Combines:
    - Official MoSPI Base-2012 series (`2013-01` to `2025-12`) for General, Food &
      Beverages, and Fuel & Light, cross-validated against RBI DBIE Table 163 over
      the overlapping `2024-04` to `2025-12` window.
    - RBI DBIE Base-2024 series (`2025-01` to `2026-10`) supplemented by MoSPI Base-2024
      Food and Fuel components (`2025-01` to `2026-10`) for continuous Core & Food
      coverage through October 2026.

    Core CPI is computed using official weights:
    - Base 2012 (through Dec 2025): 45.86% Food, 6.84% Fuel, 47.30% Core.
    - Base 2024 (Jan–Oct 2026): directly from RBI's published Core index (Jan–Jun 2026)
      and the official Base-2024 identity (36.75% Food, 53.04% Core, 10.21% Fuel)
      for Jul–Oct 2026.
    """
    rbi_cpi_path = raw_dir / "Consumer Price Index - Monthly.xlsx"
    mospi_2012_path = raw_dir / "mospi_cpi_combined_base2012_2013_2025.csv"
    mospi_2024_path = raw_dir / "mospi_cpi_combined_base2024_2025_2026.csv"

    rbi_df = parse_rbi_cpi_excel(rbi_cpi_path)

    # 1. Load MoSPI Base 2012 (2013-01 to 2025-12)
    m12 = pd.read_csv(mospi_2012_path)
    m12["month_num"] = m12["month"].str.strip().str.lower().map(MONTH_NAME_TO_NUM)
    m12["Date"] = (
        pd.to_datetime(
            m12["year"].astype(str) + "-" + m12["month_num"].astype(str).str.zfill(2) + "-01"
        )
        + pd.offsets.MonthEnd(0)
    )
    m12["index"] = pd.to_numeric(m12["index"], errors="raise")
    piv12 = m12.pivot_table(index="Date", columns="group", values="index", aggfunc="first").sort_index()
    piv12 = piv12.rename(
        columns={
            "General": "Headline_Index",
            "Food and Beverages": "Food_Index",
            "Fuel and Light": "Fuel_Index",
        }
    )

    # Cross-check MoSPI Base-2012 against RBI DBIE Excel Base-2012 overlap (2024-04..2025-12)
    overlap_12 = piv12.index.intersection(rbi_df.dropna(subset=["headline_2012"]).index)
    max_diff_h = (piv12.loc[overlap_12, "Headline_Index"] - rbi_df.loc[overlap_12, "headline_2012"]).abs().max()
    if max_diff_h > 0.05:
        raise ValueError(f"Base-2012 overlap mismatch between MoSPI and RBI Excel: max diff = {max_diff_h}")

    # Compute Base-2012 Core Index using official weights (45.86% Food, 6.84% Fuel, 47.30% Core)
    piv12["Core_Index"] = (
        piv12["Headline_Index"]
        - WEIGHT_FOOD_2012 * piv12["Food_Index"]
        - WEIGHT_FUEL_2012 * piv12["Fuel_Index"]
    ) / WEIGHT_CORE_2012
    piv12["CPI_Base_Year"] = 2012

    # Compute YoY % inflation strictly within Base 2012=100
    for col in ("Headline", "Food", "Fuel", "Core"):
        piv12[f"{col}_CPI_YoY"] = ((piv12[f"{col}_Index"] / piv12[f"{col}_Index"].shift(12)) - 1.0) * 100.0

    # 2. Load MoSPI Base 2024 + RBI DBIE Base 2024 (2025-01 to 2026-10)
    m24 = pd.read_csv(mospi_2024_path)
    m24["month_num"] = m24["month"].str.strip().str.lower().map(MONTH_NAME_TO_NUM)
    m24["Date"] = (
        pd.to_datetime(
            m24["year"].astype(str) + "-" + m24["month_num"].astype(str).str.zfill(2) + "-01"
        )
        + pd.offsets.MonthEnd(0)
    )
    m24["series_name"] = m24["group"].fillna(m24["division"])
    m24["index"] = pd.to_numeric(m24["index"], errors="raise")
    piv24 = m24.pivot_table(index="Date", columns="series_name", values="index", aggfunc="first").sort_index()

    base24 = pd.DataFrame(index=piv24.index)
    # Prefer RBI DBIE Excel where available, falling back to identical MoSPI Base-2024
    base24["Headline_Index"] = rbi_df["headline_2024"].reindex(base24.index).fillna(piv24["CPI (General)"])
    base24["Food_Index"] = rbi_df["food_2024"].reindex(base24.index).fillna(piv24["Food and beverages"])
    base24["Fuel_Index"] = (
        WEIGHT_ELEC_FUEL_2024 * piv24["Electricity, gas and other fuels"]
        + WEIGHT_TRANSP_FUEL_2024 * piv24["Operation of personal transport equipment"]
    ) / (WEIGHT_ELEC_FUEL_2024 + WEIGHT_TRANSP_FUEL_2024)

    core_24_resid = (
        base24["Headline_Index"]
        - WEIGHT_FOOD_2024 * base24["Food_Index"]
        - WEIGHT_ELEC_FUEL_2024 * piv24["Electricity, gas and other fuels"]
        - WEIGHT_TRANSP_FUEL_2024 * piv24["Operation of personal transport equipment"]
    ) / WEIGHT_CORE_2024
    base24["Core_Index"] = rbi_df["core_2024"].reindex(base24.index).fillna(core_24_resid)
    base24["CPI_Base_Year"] = 2024

    # Compute YoY % inflation strictly within Base 2024=100 (yields clean 2026-01..2026-10)
    for col in ("Headline", "Food", "Fuel", "Core"):
        base24[f"{col}_CPI_YoY"] = ((base24[f"{col}_Index"] / base24[f"{col}_Index"].shift(12)) - 1.0) * 100.0

    # Stitch: 2014-01..2025-12 from Base 2012, 2026-01 onward from Base 2024
    cpi_2014_2025 = piv12.loc["2014-01-31":"2025-12-31"]
    cpi_2026 = base24.loc["2026-01-31":]
    cpi_combined = pd.concat([cpi_2014_2025, cpi_2026], axis=0).sort_index()
    cpi_combined.index.name = "Date"
    return cpi_combined


def load_and_clean_repo_rate(raw_dir: Path, end_date: pd.Timestamp) -> pd.DataFrame:
    """
    Parse irregular RBI Policy Repo Rate announcements and resample to Month-End.

    Economic rationale:
    - Monetary policy decisions occur on irregular MPC meeting dates (or unscheduled
      inter-meeting cuts such as March/May 2020). Between announcements, the active
      policy stance remains constant at the last announced Repo Rate.
    - Reindexing to a continuous daily calendar and forward-filling (`ffill`) models
      the prevailing daily policy stance; taking the month-end (`last()`) value
      aligns the active policy rate with the end-of-month CPI observation.
    """
    repo_files = list(raw_dir.glob("Major Monetary Policy Rates*.xlsx"))
    if not repo_files:
        raise FileNotFoundError("Policy Repo Rate Excel file not found in data/raw/")

    wb = openpyxl.load_workbook(repo_files[0], data_only=True)
    ws = wb["Report 1"]

    records = []
    for r in range(1, ws.max_row + 1):
        dt_val = ws.cell(r, 2).value
        repo_val = ws.cell(r, 4).value
        if hasattr(dt_val, "year") and isinstance(repo_val, (int, float)):
            records.append({"Date": pd.Timestamp(dt_val).normalize(), "Repo_Rate": float(repo_val)})
    wb.close()

    repo_df = pd.DataFrame(records).sort_values("Date").drop_duplicates(subset=["Date"], keep="last")
    repo_df = repo_df.set_index("Date")

    # Continuous daily calendar from earliest announcement to latest CPI month-end
    daily_idx = pd.date_range(start=repo_df.index.min(), end=end_date, freq="D")
    daily_repo = repo_df.reindex(daily_idx).ffill()

    # Resample to Month-End (pandas >= 2.2 uses 'ME')
    monthly_repo = daily_repo.resample("ME").last()
    monthly_repo.index.name = "Date"
    return monthly_repo


def build_merged_dataset(
    raw_dir: Path = Path("data/raw"),
    processed_dir: Path = Path("data/processed"),
    start_date: str = "2015-01-31",
) -> pd.DataFrame:
    """
    Execute end-to-end ETL pipeline and export `rbi_cpi_repo_merged_2015_2026.csv`.

    Computes:
    - `Real_Repo_Rate` = `Repo_Rate - Headline_CPI_YoY` (ex-post real policy stance).
    - `d_Repo` = MoM change in Policy Repo Rate (percentage points).
    - `d_CPI_YoY` = MoM change in Headline CPI YoY inflation (percentage points).
    - `d_Core_CPI_YoY` = MoM change in Core CPI YoY inflation (percentage points).
    First-differences remove non-stationary trend/level persistence so cross-correlation
    tests capture genuine dynamic policy transmission rather than spurious co-movement.
    """
    cpi_df = load_and_clean_cpi(raw_dir)
    repo_df = load_and_clean_repo_rate(raw_dir, end_date=cpi_df.index.max())

    # Inner-join on Month-End starting from 2014-12-31 so 2015-01-31 has valid 1st-differences
    pre_start = (pd.Timestamp(start_date) - pd.offsets.MonthEnd(1)).strftime("%Y-%m-%d")
    merged = cpi_df.join(repo_df, how="inner").loc[pre_start:].copy()

    merged["Real_Repo_Rate"] = merged["Repo_Rate"] - merged["Headline_CPI_YoY"]
    merged["Core_Real_Repo_Rate"] = merged["Repo_Rate"] - merged["Core_CPI_YoY"]
    merged["d_Repo"] = merged["Repo_Rate"].diff()
    merged["d_Repo_Hike"] = merged["d_Repo"].clip(lower=0.0)
    merged["d_Repo_Cut"] = merged["d_Repo"].clip(upper=0.0)
    merged["d_CPI_YoY"] = merged["Headline_CPI_YoY"].diff()
    merged["d_Core_CPI_YoY"] = merged["Core_CPI_YoY"].diff()

    # Filter to analysis window (2015-01-31 onward)
    merged = merged.loc[start_date:].copy()

    # Order columns cleanly and round derived floating metrics for readability
    ordered_cols = [
        "CPI_Base_Year",
        "Headline_Index",
        "Food_Index",
        "Fuel_Index",
        "Core_Index",
        "Headline_CPI_YoY",
        "Food_CPI_YoY",
        "Fuel_CPI_YoY",
        "Core_CPI_YoY",
        "Repo_Rate",
        "Real_Repo_Rate",
        "Core_Real_Repo_Rate",
        "d_Repo",
        "d_Repo_Hike",
        "d_Repo_Cut",
        "d_CPI_YoY",
        "d_Core_CPI_YoY",
    ]
    merged = merged[ordered_cols].round(4)

    # Strict validation: zero missing values, strict monotonic Month-End index
    if merged.isna().any().any():
        missing = merged.isna().sum()
        raise ValueError(f"Unexpected missing values detected:\n{missing[missing > 0]}")
    if not merged.index.is_monotonic_increasing:
        raise ValueError("Merged index is not monotonically increasing.")
    if not (merged.index == (merged.index + pd.offsets.MonthEnd(0))).all():
        raise ValueError("Merged index contains non-Month-End dates.")

    processed_dir.mkdir(parents=True, exist_ok=True)
    out_path = processed_dir / "rbi_cpi_repo_merged_2015_2026.csv"
    merged.to_csv(out_path, date_format="%Y-%m-%d")
    return merged


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Build merged RBI Repo Rate & CPI dataset.")
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"), help="Path to raw data directory.")
    parser.add_argument("--processed-dir", type=Path, default=Path("data/processed"), help="Path to processed output directory.")
    parser.add_argument("--start-date", type=str, default="2015-01-31", help="Analysis start date (YYYY-MM-DD).")
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    df_out = build_merged_dataset(
        raw_dir=args.raw_dir,
        processed_dir=args.processed_dir,
        start_date=args.start_date,
    )
    print(f"Exported {len(df_out)} monthly rows ({df_out.index.min().date()} to {df_out.index.max().date()})")
    print("Missing values per column:", df_out.isna().sum().to_dict())
    print("\nSummary statistics:\n", df_out[["Headline_CPI_YoY", "Core_CPI_YoY", "Food_CPI_YoY", "Repo_Rate", "Real_Repo_Rate", "Core_Real_Repo_Rate"]].describe().round(2))
