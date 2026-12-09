"""RBI DBIE Excel parser and FRED macro control ingestion (WACR, 10Y G-Sec, USD/INR, Brent)."""

from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
from typing import Dict, Optional, Tuple

import openpyxl
import pandas as pd
import requests
from pydantic import BaseModel, Field

FY_MONTHS: Tuple[str, ...] = ("Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec", "Jan", "Feb", "Mar")
FRED_SERIES: Dict[str, Tuple[str, str, str]] = {
    "WACR": ("IRSTCI01INM156N", "fred_india_wacr_IRSTCI01INM156N.csv", "last"),
    "GSec_10Y": ("INDIRLTLT01STM", "fred_india_10y_gsec_INDIRLTLT01STM.csv", "last"),
    "USD_INR": ("DEXINUS", "fred_usdinr_DEXINUS.csv", "mean"),
    "Brent_Crude": ("MCOILBRENTEU", "fred_brent_MCOILBRENTEU.csv", "last"),
}


class RBIRepoRecord(BaseModel):
    effective_date: date
    repo_rate: float = Field(..., ge=0.0, le=25.0)


class MacroSeriesRecord(BaseModel):
    obs_date: date
    value: float = Field(..., gt=-50.0, lt=10000.0)


def fy_month_to_month_end(fy_label: str, month_abbr: str) -> pd.Timestamp:
    start_year = int(str(fy_label).strip()[:4])
    m = FY_MONTHS.index(month_abbr) + 4
    cal_year, m = (start_year, m) if m <= 12 else (start_year + 1, m - 12)
    return pd.Timestamp(year=cal_year, month=m, day=1) + pd.offsets.MonthEnd(0)


def parse_rbi_cpi_excel(xlsx_path: Path) -> pd.DataFrame:
    wb = openpyxl.load_workbook(xlsx_path, data_only=True)
    ws = wb["CPI- Current Series"]
    blocks = [
        ("CPI: Combined: All India General Index", "(Base: CPI-2012", "headline_2012"),
        ("CPI: Combined: All India General Index", "(Base: CPI-2024", "headline_2024"),
        ("CPI Combined: All India Food and beverages", "(Base: CPI-2012", "food_2012"),
        ("CPI Combined: All India Food and beverages", "(Base: CPI-2024", "food_2024"),
        ("CPI Combined: Core: CPI excluding Food and Fuel", "(Base: CPI-2024", "core_2024"),
    ]
    records: Dict[pd.Timestamp, Dict[str, float]] = {}
    r = 1
    while r <= ws.max_row:
        col_b = str(ws.cell(r, 2).value or "").strip()
        if col_b.startswith(("Notes :", "Sources :")):
            break
        row_txt = " ".join(str(ws.cell(r, c).value or "").strip() for c in range(1, 15))
        key: Optional[str] = next((k for t, b, k in blocks if t in col_b and b in row_txt), None)
        if key is None:
            r += 1
            continue
        r += 1
        while r <= ws.max_row:
            fy = str(ws.cell(r, 2).value or "").strip()
            if (fy == "" and len(records) > 0) or "CPI" in fy or "Notes" in fy:
                if fy == "" and r + 1 <= ws.max_row and len(str(ws.cell(r + 1, 2).value or "").strip()) >= 7:
                    r += 1
                    continue
                break
            if len(fy) >= 7 and fy[4] == "-" and fy[:4].isdigit():
                for i, m_abbr in enumerate(FY_MONTHS):
                    val = ws.cell(r, 3 + i).value
                    if isinstance(val, (int, float)):
                        records.setdefault(fy_month_to_month_end(fy, m_abbr), {})[key] = float(val)
            r += 1
    wb.close()
    df = pd.DataFrame.from_dict(records, orient="index").sort_index()
    df.index.name = "Date"
    return df


def parse_rbi_repo_rate(raw_dir: Path, end_date: pd.Timestamp) -> pd.DataFrame:
    repo_files = list(raw_dir.glob("Major Monetary Policy Rates*.xlsx"))
    if not repo_files:
        raise FileNotFoundError("Policy Repo Rate Excel file not found in datasets/raw/")
    wb = openpyxl.load_workbook(repo_files[0], data_only=True)
    ws = wb["Report 1"]
    rows = []
    for r in range(1, ws.max_row + 1):
        dt_val, repo_val = ws.cell(r, 2).value, ws.cell(r, 4).value
        if hasattr(dt_val, "year") and isinstance(repo_val, (int, float)):
            rec = RBIRepoRecord(effective_date=pd.Timestamp(dt_val).date(), repo_rate=float(repo_val))
            rows.append({"Date": pd.Timestamp(rec.effective_date), "Repo_Rate": rec.repo_rate})
    wb.close()

    repo_df = pd.DataFrame(rows).sort_values("Date").drop_duplicates("Date", keep="last").set_index("Date")
    daily_idx = pd.date_range(start=repo_df.index.min(), end=end_date, freq="D")
    monthly = repo_df.reindex(daily_idx).ffill().resample("ME").last()
    monthly.index.name = "Date"
    return monthly


def fetch_fred_series(series_id: str, col_name: str, cache_path: Path, agg: str = "last", refresh: bool = False) -> pd.Series:
    if not cache_path.exists() or refresh:
        resp = requests.get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}", timeout=20)
        resp.raise_for_status()
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        cache_path.write_text(resp.text, encoding="utf-8")

    raw = pd.read_csv(cache_path)
    dcol, vcol = raw.columns[0], raw.columns[1]
    raw[dcol] = pd.to_datetime(raw[dcol], errors="coerce")
    raw[vcol] = pd.to_numeric(raw[vcol], errors="coerce")
    raw = raw.dropna(subset=[dcol, vcol])
    for row in raw.to_dict(orient="records"):
        MacroSeriesRecord(obs_date=row[dcol].date(), value=float(row[vcol]))

    s = raw.set_index(dcol)[vcol].sort_index()
    out = s.resample("ME").mean() if agg == "mean" else s.resample("ME").last()
    out.name = col_name
    out.index.name = "Date"
    return out


def load_macro_controls(raw_dir: Path = Path("datasets/raw"), refresh: bool = False) -> pd.DataFrame:
    df = pd.concat(
        [fetch_fred_series(sid, col, raw_dir / fname, agg=agg, refresh=refresh) for col, (sid, fname, agg) in FRED_SERIES.items()],
        axis=1,
    ).sort_index()
    df.index.name = "Date"
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", type=Path, default=Path("datasets/raw"))
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()
    df = load_macro_controls(raw_dir=args.raw_dir, refresh=args.refresh)
    print(f"Macro controls: {df.shape} ({df.index.min().date()} to {df.index.max().date()})")
