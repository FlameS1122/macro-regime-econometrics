"""
Reproducible MoSPI eSankhyiki CPI Data Fetcher.

Queries the official MoSPI eSankhyiki REST API (`https://api.mospi.gov.in`)
to refresh All-India Combined CPI data for Base 2012=100 or Base 2024=100
into `data/raw/`.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd
import requests

MOSPI_CPI_ENDPOINT = "https://api.mospi.gov.in/api/cpi/getCPIIndex"


def fetch_mospi_cpi(
    base_year: str = "2024",
    limit: int = 5000,
    timeout: int = 30,
) -> pd.DataFrame:
    """Fetch All-India Combined CPI records from MoSPI eSankhyiki API."""
    params: Dict[str, Any] = {
        "base_year": base_year,
        "Format": "JSON",
        "limit": limit,
    }
    resp = requests.get(MOSPI_CPI_ENDPOINT, params=params, timeout=timeout)
    resp.raise_for_status()
    payload = resp.json()

    records: List[Dict[str, Any]] = payload.get("data", payload if isinstance(payload, list) else [])
    if not records:
        raise ValueError(f"No CPI records returned from MoSPI API for base_year={base_year}.")

    df = pd.DataFrame(records)
    if "state" in df.columns and "sector" in df.columns:
        df = df[(df["state"] == "All India") & (df["sector"] == "Combined")].copy()
    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch MoSPI eSankhyiki CPI data.")
    parser.add_argument("--base-year", choices=["2012", "2024"], default="2024", help="CPI base year to fetch.")
    parser.add_argument("--out-dir", type=Path, default=Path("data/raw"), help="Output directory for raw CSV.")
    args = parser.parse_args()

    df = fetch_mospi_cpi(base_year=args.base_year)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    filename = (
        "mospi_cpi_combined_base2012_latest.csv"
        if args.base_year == "2012"
        else "mospi_cpi_combined_base2024_latest.csv"
    )
    out_path = args.out_dir / filename
    df.to_csv(out_path, index=False)
    print(f"Saved {len(df)} rows to {out_path}")


if __name__ == "__main__":
    main()
