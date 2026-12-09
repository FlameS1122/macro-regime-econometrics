# Indian Inflation & RBI Repo Rate Time-Series Explorer (2015–2026)

**Repository:** `macro-regime-econometrics`  
A reproducible macro-econometric time-series analysis examining how the Reserve Bank of India (RBI) calibrated its Policy Repo Rate against Consumer Price Index (CPI) inflation dynamics from **January 2015 through October 2026** (142 monthly observations).

---

## 1. Core Research Questions

1. **Monetary Policy & Inflation Regime Timeline:** How did the RBI adjust the Policy Repo Rate in response to Headline CPI swings — including breaches of India's statutory **2%–6% Flexible Inflation Targeting (FIT)** tolerance band?
2. **Core vs. Headline Decomposition:** Where does monetary policy exert measurable traction (demand-pull **Core CPI**) versus where do exogenous **supply shocks (Food & Fuel)** drive headline volatility?
3. **Monetary Transmission Lag:** How many months does it take for a Policy Repo Rate hike or cut ($\Delta \text{Repo}_t$) to visibly impact inflation momentum ($\Delta \text{CPI}_{t+k}$)?

---

## 2. Data Sources & Engineering

All raw files are stored untouched in `datasets/raw/`:

| Dataset                                                        | Source                                                 | Coverage & Role                                                                                                                                                                                                                                                      |
| :------------------------------------------------------------- | :----------------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `Consumer Price Index - Monthly.xlsx`                          | **RBI DBIE** (Handbook of Statistics, Table 163)       | Monthly CPI Combined General, Food & Beverages, and Core (Base `2012=100` for Apr 2024–Dec 2025; Base `2024=100` for Jan 2025–Oct 2026).                                                                                                                             |
| `mospi_cpi_combined_base2012_2013_2025.csv`                    | **MoSPI eSankhyiki Official API** (`api.mospi.gov.in`) | Full Base `2012=100` monthly All-India Combined CPI (General, Food & Beverages, Fuel & Light) for Jan 2013–Dec 2025 — bridging the 2015–2024 window omitted from RBI DBIE's default 2-year table export and cross-validated against RBI DBIE over Apr 2024–Dec 2025. |
| `mospi_cpi_combined_base2024_2025_2026.csv`                    | **MoSPI eSankhyiki Official API** (`api.mospi.gov.in`) | Base `2024=100` monthly Combined CPI sub-components (`Electricity, gas and other fuels` and `Operation of personal transport equipment`) extending Core & Food coverage through Oct 2026.                                                                            |
| `Major Monetary Policy Rates and Reserve Requirements ...xlsx` | **RBI DBIE** (Key Rates)                               | Discrete MPC effective dates and Policy Repo Rate changes from 2001 through Dec 2026.                                                                                                                                                                                |

### Key Econometric Transformations (`econometrics/pipeline.py`)
- **Within-Base YoY % Inflation:** Computed as $\left(\frac{\text{CPI}_t}{\text{CPI}_{t-12}} - 1\right) \times 100$ strictly within `Base 2012=100` (through Dec 2025) and `Base 2024=100` (Jan–Oct 2026). This eliminates Indian seasonal harvest/monsoon cycles without introducing an artificial index-level break at the 2024 base-year transition.
- **Core CPI Construction:** Derived via official MoSPI/RBI basket weights:
  - *Base 2012=100 (2015–2025):* $45.86\%$ Food & Beverages, $6.84\%$ Fuel & Light, $47.30\%$ Core.
  - *Base 2024=100 (2026):* Uses RBI's directly published Core index (Jan–Jun 2026) and the official Base-2024 exclusion identity ($36.75\%$ Food, $10.21\%$ Fuel/Transport Energy, $53.04\%$ Core) for Jul–Oct 2026.
- **Daily Forward-Fill & Month-End Alignment:** Irregular MPC announcement dates are expanded onto a continuous daily calendar, forward-filled (`ffill`) to capture the active policy stance on every day between meetings, and resampled to Month-End (`last()`).
- **Stationary First-Differences:** Computes $\Delta \text{Repo}_t$, $\Delta \text{Headline CPI YoY}_t$, and $\Delta \text{Core CPI YoY}_t$ so lead-lag cross-correlations avoid spurious co-movement driven by persistent rate/inflation levels.
- **Ex-Post Real Policy Rate:** $\text{Real Repo Rate}_t = \text{Repo Rate}_t - \text{Headline CPI YoY}_t$ (plus Core-based $\text{Core Real Repo Rate}_t = \text{Repo Rate}_t - \text{Core CPI YoY}_t$).
- **Asymmetric Policy Shocks:** Splits $\Delta \text{Repo}_t$ into `d_Repo_Hike` ($\ge 0$) and `d_Repo_Cut` ($\le 0$) to test asymmetric transmission.

Output dataset: [`datasets/processed/rbi_cpi_repo_merged_2015_2026.csv`](datasets/processed/rbi_cpi_repo_merged_2015_2026.csv) (**142 monthly rows**, `2015-01-31` to `2026-10-31`, **0 missing values**).

---

## 3. Key Empirical Findings

### A. Regime Timeline & FIT Tolerance Band Breaches
- Across 142 months (Jan 2015 – Oct 2026), Headline CPI YoY averaged **4.71%** (`std = 1.57%`) against an average Policy Repo Rate of **5.77%** (`Real Rate mean = +1.06%`).
- **Upper Band Breaches (> 6.0%):** **30 months** (`21.1%` of sample), peaking at **7.79%** in April 2022 and triggering **+250 bps** of rate hikes (`4.00%` → `6.50%`) between May 2022 and February 2023. After easing to `5.25%` in Dec 2025, a sharp food-led rebound to **6.08%** in Oct 2026 prompted renewed tightening (`5.50%` in Oct 2026, `6.00%` in Dec 2026).
- **Lower Band Breaches (< 2.0%):** **7 months**, notably dipping to **0.25%** in Oct 2025 when Food & Beverages fell into **-3.72%** YoY deflation.

![Regime Timeline](charts/01_regime_timeline.png)

### B. Supply Shocks vs. Core Demand Pressure
- **Food & Beverages** exhibited more than **3.5x the volatility of Core CPI** (`std = 3.19%`, range `-3.72%` to `+12.16%` vs. Core `std = 0.90%`, range `3.07%` to `7.09%`).
- While food spikes drove temporary Headline breaches (e.g., Dec 2019–Feb 2020 and Jul–Aug 2023), **Core CPI** stayed persistently above 5.8% throughout 2021–2022 (peaking at `7.09%` in Apr 2022) during negative real policy rates (`min = -3.79%`), before restrictive positive real rates cooled Core inflation back to `3.07%–4.62%` across 2024–2026.

![Headline vs Core](charts/02_headline_vs_core.png)

### C. Monetary Transmission Lag (0–24 Months)
- **Headline CPI:** Cross-correlations between $\Delta \text{Repo}_t$ and $\Delta \text{Headline CPI}_{t+k}$ do not cross the 95% significance bounds (`±1.96/√N`) at any lag $k \in [0, 24]$, because high-frequency food supply shocks drown out the monetary signal.
- **Core CPI:** Stripping out Food and Fuel reveals a textbook, statistically significant **negative transmission channel** concentrated at **10–18 months**:
  - **$k = 10$ months:** $r = -0.2293$ ($p = 0.0082$)
  - **$k = 14$ months (Peak):** $r = -0.3016$ ($p = 0.0005$)
  - **$k = 18$ months:** $r = -0.1806$ ($p = 0.0448$)
- These empirical lags align closely with the RBI's stated **3–6 quarter** monetary policy transmission horizon.

![Transmission Lag Cross-Correlogram](charts/03_transmission_lag.png)

### D. Structural Econometric Diagnostics (`econometrics/models.py`)
- **Formal Stationarity (ADF & KPSS):** Confirms `Headline_CPI_YoY`, `Core_CPI_YoY`, and `Repo_Rate` are `I(1)` in levels and stationary `I(0)` after first-differencing (`d_CPI_YoY`, `d_Core_CPI_YoY`, `d_Repo`), while `IIP_Growth_YoY` is `I(0)` stationary.
- **Jordà Local Projections (LP) with Newey-West HAC Bands:** Estimates $\pi^{\text{core}}_{t+h} - \pi^{\text{core}}_{t-1} = \alpha_h + \beta_h \Delta \text{Repo}_t + \sum_{j=1}^{p} \gamma_{h,j} X_{t-j} + \varepsilon_{t+h}$ controlling for lagged Core CPI, MoSPI IIP Growth, Brent Crude YoY, and USD/INR YoY. A `+25 bps` Repo hike yields significant Core CPI cooling of **-0.38 pp at h=14m** ($p = 0.0029$) and **-0.49 pp at h=18m** ($p < 0.0001$) with 90% and 95% HAC bands.
- **Asymmetric Local Projections:** Separates rate hikes (`d_Repo_Hike`) from rate cuts (`d_Repo_Cut`) to test transmission asymmetry.

![Jordà Local Projections & Asymmetric Transmission](charts/04_econometric_diagnostics.png)

### E. 4-Variable SVAR, FEVD & Two-Stage Money Market Pass-Through
- **4-Variable Monthly SVAR (`[IIP_Growth_YoY, Core_CPI_YoY, Brent_YoY, Repo_Rate]`):** Recursive Cholesky identification (policy ordered last) shows Core CPI Forecast Error Variance explained by Policy Repo Rate rising from `0.03%` at $h=1$ to **`12.27%` at $h=24$**.
- **Two-Stage Pass-Through (`+100 bps` Repo Shock):**
  - *Stage 1 (Money Market — WACR):* **`+62 bps`** at $h=0$ and **`+95 bps`** at $h=1$ ($p < 0.0001$).
  - *Stage 1b (10-Year G-Sec Yield):* **`+22 bps`** at $h=0$, **`+38 bps`** at $h=1$, **`+74 bps`** at $h=18$.
  - *Stage 2 (Core CPI YoY):* **`-1.53 pp`** at $h=14$ ($p = 0.0029$), **`-1.95 pp`** at $h=18$ ($p < 0.0001$).

![4-Variable SVAR, FEVD & Two-Stage Pass-Through](charts/05_svar_fevd_passthrough.png)

---

## 4. Repository Structure & Reproduction

- **Live Telemetry Web App (GitHub Pages):** https://flames1122.github.io/macro-regime-econometrics/

```text
macro-regime-econometrics/
├── .github/
│   └── workflows/
│       ├── ci.yml                  # Automated Python pipeline, econometric checks & pytest CI
│       └── deploy-pages.yml        # Vite build & GitHub Pages deployment for frontend/
├── .streamlit/
│   └── config.toml                 # Warm editorial theme config for Streamlit dashboard
├── charts/                         # High-resolution 300 DPI PNG visualizations (01..05)
├── datasets/
│   ├── raw/                        # RBI DBIE Excel workbooks + cached MoSPI API & FRED macro CSVs
│   └── processed/                  # Merged CPI/Repo/Market (142 rows) & Full Macro Panel +IIP (135 rows)
├── econometrics/
│   ├── __init__.py
│   ├── mospi_ingest.py             # Automated MoSPI eSankhyiki CPI & IIP ingestion + Pydantic validation
│   ├── rbi_fred_ingest.py          # RBI DBIE parser + WACR, 10Y G-Sec, USD/INR, Brent Crude ingestion
│   ├── pipeline.py                 # Cleaning, base-consistent YoY, daily ffill, HP gap, merge & validation
│   ├── models.py                   # ADF/KPSS, Newey-West HAC, Jordà LP, 4-var SVAR/FEVD, Taylor rule
│   ├── plots.py                    # 300-DPI regime, decomposition, CCF, LP & SVAR/FEVD figure generators
│   └── web_export.py               # RFC-8259 JSON exporter generating frontend/public/macro_results.json
├── frontend/                       # Interactive React + TypeScript + Tailwind + Framer Motion web app
│   ├── public/
│   │   └── macro_results.json      # Exported 142-month telemetry & econometric results payload
│   └── src/
│       ├── components/
│       │   ├── HeroCover.tsx       # Full-screen landing cover + live 3D telemetry canvas trigger
│       │   ├── HeroCurveCanvas.tsx # 60fps HTML5 3D perspective curve visualization
│       │   ├── ChapterCharts.tsx   # Interactive 5-chapter Recharts & SVG confidence ribbon charts
│       │   ├── CommandDrawer.tsx   # Slide-over sample window, shock BPS & CSV export controls
│       │   ├── MethodologyModal.tsx # KaTeX econometric derivations, stationarity & Taylor rule tables
│       │   └── TelemetryNode.tsx   # Anchored circular telemetry inspection callouts
│       ├── App.tsx                 # Main 5-chapter explorer state, keyboard & wheel choreography
│       └── types.ts                # Shared TypeScript interfaces for macro_results.json
├── research_notebook/
│   └── macro_regime_explorer.ipynb # Modular walkthrough importing econometrics/ & displaying diagnostics
├── tests/
│   ├── test_pipeline.py            # Basket weights (1.0000), zero NaNs & Pydantic schema tests
│   └── test_models.py              # Stationarity, LP/HAC no-lookahead, 4-var SVAR/FEVD & Taylor rule tests
├── streamlit_dashboard.py          # Interactive Streamlit dashboard (LP, SVAR/FEVD, Pass-Through, Taylor Rule)
├── pyproject.toml
├── requirements.txt
└── README.md
```

### How to Reproduce
```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. (Optional) Refresh MoSPI CPI/IIP & FRED macro controls
python -m econometrics.mospi_ingest --dataset all --refresh
python -m econometrics.rbi_fred_ingest --refresh

# 3. Rebuild cleaned, zero-NaN merged datasets
python -m econometrics.pipeline

# 4. Run full econometric diagnostics (ADF/KPSS, Jordà LP, 4-var SVAR/FEVD, Pass-Through, Taylor rule)
python -m econometrics.models

# 5. Regenerate all 300 DPI PNG charts and export web JSON payload
python -m econometrics.plots
python -m econometrics.web_export

# 6. Run automated pytest suite
pytest -v

# 7. Launch interactive Streamlit dashboard OR React web explorer
streamlit run streamlit_dashboard.py
# Or for the React telemetry explorer:
cd frontend && npm install && npm run dev
```
