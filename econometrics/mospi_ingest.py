"""MoSPI eSankhyiki CPI & IIP ingestion with local caching and Pydantic validation."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict, List, Optional

import pandas as pd
import requests
from pydantic import BaseModel, Field, field_validator

MOSPI_CPI_URL = "https://api.mospi.gov.in/api/cpi/getCPIIndex"
MOSPI_IIP_URL = "https://api.mospi.gov.in/api/iip/getIipData"
CPI_CACHE_FILES: Dict[str, str] = {
    "2012": "mospi_cpi_combined_base2012_2013_2025.csv",
    "2024": "mospi_cpi_combined_base2024_2025_2026.csv",
}
MONTH_NAME_TO_NUM: Dict[str, int] = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
}


class MospiCPIRecord(BaseModel):
    year: int = Field(..., ge=2010, le=2035)
    month: str
    index: float = Field(..., gt=0.0)
    base_year: str

    @field_validator("month")
    @classmethod
    def valid_month(cls, v: str) -> str:
        if v.strip().lower() not in MONTH_NAME_TO_NUM:
            raise ValueError(f"Invalid month: {v}")
        return v.strip()


class MospiIIPRecord(BaseModel):
    year: int = Field(..., ge=2010, le=2035)
    month: str
    index: float = Field(..., gt=0.0)
    base_year: str = "2011-12"

    @field_validator("month")
    @classmethod
    def valid_month(cls, v: str) -> str:
        if v.strip().lower() not in MONTH_NAME_TO_NUM:
            raise ValueError(f"Invalid month: {v}")
        return v.strip()


def _filter_cpi_categories(df: pd.DataFrame, base_year: str) -> pd.DataFrame:
    """Restrict raw MoSPI CPI rows to All-India Combined basket series used by the pipeline."""
    if {"state", "sector"}.issubset(df.columns):
        df = df[(df["state"] == "All India") & (df["sector"] == "Combined")].copy()
    if base_year == "2012" and "group" in df.columns:
        mask = df["group"].isin(["General", "Food and Beverages", "Fuel and Light"])
        if "subgroup" in df.columns:
            mask = mask & (df["subgroup"].isna() | df["subgroup"].astype(str).str.endswith("-Overall"))
        df = df[mask].copy()
    elif base_year == "2024" and {"division", "group"}.issubset(df.columns):
        if "series" in df.columns:
            df = df[df["series"] == "Current"].copy()
        top_level = df["division"].isin(["CPI (General)", "Food and beverages"]) & df["group"].isna()
        fuel_groups = df["group"].isin(["Electricity, gas and other fuels", "Operation of personal transport equipment"])
        df = df[top_level | fuel_groups].copy()
    return df


def fetch_mospi_cpi(
    base_year: str = "2024",
    cache_path: Optional[Path] = None,
    refresh: bool = False,
    limit: int = 5000,
) -> pd.DataFrame:
    if cache_path and cache_path.exists() and not refresh:
        df = pd.read_csv(cache_path)
    else:
        resp = requests.get(MOSPI_CPI_URL, params={"base_year": base_year, "Format": "JSON", "limit": limit}, timeout=30)
        resp.raise_for_status()
        payload = resp.json()
        df = _filter_cpi_categories(
            pd.DataFrame(payload.get("data", payload if isinstance(payload, list) else [])),
            base_year=base_year,
        )
        if cache_path:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(cache_path, index=False)

    if df.empty:
        raise ValueError(f"Empty MoSPI CPI data for base_year={base_year}")
    df["index"] = pd.to_numeric(df["index"], errors="raise")
    for r in df.to_dict(orient="records"):
        by = str(r.get("base_year") or r.get("baseyear") or base_year)
        MospiCPIRecord(year=int(r["year"]), month=str(r["month"]), index=float(r["index"]), base_year=by)
    return df


def fetch_mospi_iip(
    base_year: str = "2011-12",
    cache_path: Optional[Path] = Path("datasets/raw/mospi_iip_monthly_general.csv"),
    refresh: bool = False,
) -> pd.DataFrame:
    if cache_path and cache_path.exists() and not refresh:
        raw = pd.read_csv(cache_path)
    else:
        rows: List[Dict[str, Any]] = []
        page = 1
        while True:
            resp = requests.get(
                MOSPI_IIP_URL,
                params={"base_year": base_year, "frequency": "Monthly", "type": "General", "Format": "JSON", "limit": 200, "page": page},
                timeout=30,
            )
            resp.raise_for_status()
            payload = resp.json()
            batch = payload.get("data", [])
            if not batch:
                break
            rows.extend(batch)
            if page >= int(payload.get("meta_data", {}).get("totalPages", 1)):
                break
            page += 1
        raw = pd.DataFrame(rows)
        if cache_path:
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            raw.to_csv(cache_path, index=False)

    if raw.empty:
        raise ValueError("Empty MoSPI IIP data")
    raw["index"] = pd.to_numeric(raw["index"], errors="raise")
    for r in raw.to_dict(orient="records"):
        MospiIIPRecord(year=int(r["year"]), month=str(r["month"]), index=float(r["index"]), base_year=str(r.get("base_year", base_year)))

    m_num = raw["month"].str.strip().str.lower().map(MONTH_NAME_TO_NUM)
    raw["Date"] = pd.to_datetime(raw["year"].astype(str) + "-" + m_num.astype(str).str.zfill(2) + "-01") + pd.offsets.MonthEnd(0)
    out = raw[["Date", "index"]].rename(columns={"index": "IIP_Index"}).drop_duplicates("Date", keep="last").sort_values("Date").set_index("Date")
    out["IIP_Growth_YoY"] = ((out["IIP_Index"] / out["IIP_Index"].shift(12)) - 1.0) * 100.0
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", choices=["cpi", "iip", "all"], default="all")
    ap.add_argument("--base-year", choices=["2012", "2024", "all"], default="all")
    ap.add_argument("--raw-dir", type=Path, default=Path("datasets/raw"))
    ap.add_argument("--refresh", action="store_true")
    args = ap.parse_args()
    if args.dataset in ("iip", "all"):
        iip = fetch_mospi_iip(cache_path=args.raw_dir / "mospi_iip_monthly_general.csv", refresh=args.refresh)
        print(f"IIP: {len(iip)} rows")
    if args.dataset in ("cpi", "all"):
        bases = ["2012", "2024"] if args.base_year == "all" else [args.base_year]
        for by in bases:
            fname = CPI_CACHE_FILES[by]
            cpi = fetch_mospi_cpi(base_year=by, cache_path=args.raw_dir / fname, refresh=args.refresh)
            print(f"CPI ({by}): {len(cpi)} rows")
