"""
Macro-Econometric Diagnostics Module for Indian Inflation & RBI Repo Rate (2015–2026).

Provides self-contained, reproducible implementations (using NumPy, SciPy, and Pandas) of:
1. Formal Unit-Root & Stationarity Tests:
   - Augmented Dickey-Fuller (ADF) test with AIC lag selection.
   - Kwiatkowski-Phillips-Schmidt-Shin (KPSS) level-stationarity test.
2. Pre-Whitened & Asymmetric Transmission Diagnostics:
   - AR(p) pre-whitened lead-lag cross-correlogram (Box-Jenkins) to remove
     serial-correlation bias in significance bounds.
   - Asymmetric monetary transmission CCF (`d_Repo_Hike` vs. `d_Repo_Cut`).
3. Vector Autoregression (VAR), Granger Causality & Impulse Responses:
   - Multivariate VAR(p) with AIC/BIC lag selection.
   - Block F-test for Granger causality (`d_Repo -> d_Core_CPI_YoY` and reverse).
   - Cholesky-orthogonalized Impulse Response Functions (IRFs) with bootstrap 95% CIs.
4. Empirical RBI Reaction Function (Taylor Rule) & Regime Breakdown:
   - Inertial Taylor Rule OLS (`Repo_Rate_t ~ c + rho * Repo_Rate_{t-1} + beta * InflationGap_t`)
     across Full Sample vs. Post-FIT (MPC era, Oct 2016 onward).
   - Macro-regime summary statistics (Pre-COVID, COVID Easing, Tightening, Disinflation/Rebound).
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd
from scipy import stats


@dataclass
class VARResult:
    """Container for fitted VAR(p) model estimates."""

    cols: List[str]
    lags: int
    n_obs: int
    coefs: np.ndarray  # shape (k, k * p + 1), intercept is last column
    residuals: np.ndarray  # shape (n_obs, k)
    sigma: np.ndarray  # residual covariance matrix (k, k)
    aic: float
    bic: float


def _ols(X: np.ndarray, y: np.ndarray) -> Tuple[np.ndarray, np.ndarray, float]:
    """Solve OLS via QR/lstsq and return (beta, residuals, sigma2)."""
    beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    dof = max(len(y) - X.shape[1], 1)
    sigma2 = float((resid @ resid) / dof)
    return beta, resid, sigma2


def adf_test(series: pd.Series, max_lags: Optional[int] = None) -> Dict[str, object]:
    """
    Augmented Dickey-Fuller test (with constant, no trend) using AIC lag selection.

    H0: Series has a unit root (non-stationary).
    Critical values (with constant, T~100-250): 1%: -3.48, 5%: -2.88, 10%: -2.58.
    """
    y = series.dropna().to_numpy(dtype=float)
    n = len(y)
    if max_lags is None:
        max_lags = int(np.floor(12.0 * (n / 100.0) ** 0.25))
    max_lags = min(max_lags, max((n // 3) - 2, 0))

    dy = np.diff(y)
    best_aic = np.inf
    best_stat = np.nan
    best_lag = 0

    # Use common effective sample across lag candidates for fair AIC comparison
    start = max_lags
    y_target = dy[start:]
    n_eff = len(y_target)

    for p in range(0, max_lags + 1):
        cols = [y[start:-1]]  # lagged level y_{t-1}
        for j in range(1, p + 1):
            cols.append(dy[start - j : len(dy) - j])
        cols.append(np.ones(n_eff))
        X = np.column_stack(cols)

        beta, resid, _ = _ols(X, y_target)
        rss = float(resid @ resid)
        aic = n_eff * np.log(max(rss / n_eff, 1e-12)) + 2.0 * X.shape[1]

        if aic < best_aic:
            best_aic = aic
            best_lag = p
            dof = max(n_eff - X.shape[1], 1)
            s2 = rss / dof
            cov = s2 * np.linalg.pinv(X.T @ X)
            se_gamma = float(np.sqrt(max(cov[0, 0], 1e-16)))
            best_stat = float(beta[0] / se_gamma)

    crit_1, crit_5, crit_10 = -3.48, -2.88, -2.58
    reject_5 = bool(best_stat < crit_5)
    return {
        "adf_stat": round(best_stat, 4),
        "lags": int(best_lag),
        "n_obs": int(n_eff),
        "crit_1pct": crit_1,
        "crit_5pct": crit_5,
        "crit_10pct": crit_10,
        "stationary_5pct": reject_5,
    }


def kpss_test(series: pd.Series, lags: Optional[int] = None) -> Dict[str, object]:
    """
    KPSS level-stationarity test with Bartlett-kernel long-run variance.

    H0: Series is level-stationary.
    Critical values (level): 10%: 0.347, 5%: 0.463, 1%: 0.739.
    """
    y = series.dropna().to_numpy(dtype=float)
    n = len(y)
    if lags is None:
        lags = int(np.floor(4.0 * (n / 100.0) ** 0.25))

    resid = y - np.mean(y)
    s_t = np.cumsum(resid)
    numerator = float(np.sum(s_t ** 2) / (n ** 2))

    gamma_0 = float(np.sum(resid ** 2) / n)
    long_run_var = gamma_0
    for j in range(1, lags + 1):
        weight = 1.0 - j / (lags + 1.0)
        gamma_j = float(np.sum(resid[j:] * resid[:-j]) / n)
        long_run_var += 2.0 * weight * gamma_j
    long_run_var = max(long_run_var, 1e-12)

    kpss_stat = numerator / long_run_var
    crit_10, crit_5, crit_1 = 0.347, 0.463, 0.739
    return {
        "kpss_stat": round(kpss_stat, 4),
        "lags": int(lags),
        "crit_10pct": crit_10,
        "crit_5pct": crit_5,
        "crit_1pct": crit_1,
        "stationary_5pct": bool(kpss_stat < crit_5),
    }


def run_stationarity_suite(
    df: pd.DataFrame,
    cols: Sequence[str] = (
        "Headline_CPI_YoY",
        "Core_CPI_YoY",
        "Repo_Rate",
        "d_CPI_YoY",
        "d_Core_CPI_YoY",
        "d_Repo",
    ),
) -> pd.DataFrame:
    """Run both ADF (H0: unit root) and KPSS (H0: stationary) across level & differenced series."""
    rows = []
    for col in cols:
        adf = adf_test(df[col])
        kpss = kpss_test(df[col])
        rows.append(
            {
                "series": col,
                "adf_stat": adf["adf_stat"],
                "adf_lags": adf["lags"],
                "adf_stationary_5pct": adf["stationary_5pct"],
                "kpss_stat": kpss["kpss_stat"],
                "kpss_stationary_5pct": kpss["stationary_5pct"],
            }
        )
    return pd.DataFrame(rows)


def prewhiten_series(series: pd.Series, max_ar: int = 6) -> Tuple[pd.Series, int]:
    """Fit an AR(p) model (p in 0..max_ar chosen by AIC) and return whitened residuals."""
    s = series.dropna()
    y = s.to_numpy(dtype=float)
    n = len(y)
    max_p = min(max_ar, max((n // 4) - 1, 0))

    best_aic = np.inf
    best_p = 0
    best_resid = y - np.mean(y)

    eff_n = n - max_p
    y_eff = y[max_p:]

    for p in range(0, max_p + 1):
        cols = [y[max_p - j : n - j] for j in range(1, p + 1)]
        cols.append(np.ones(eff_n))
        X = np.column_stack(cols)
        _, resid, _ = _ols(X, y_eff)
        rss = float(resid @ resid)
        aic = eff_n * np.log(max(rss / eff_n, 1e-12)) + 2.0 * X.shape[1]
        if aic < best_aic:
            best_aic = aic
            best_p = p
            best_resid = resid

    out_idx = s.index[max_p:]
    return pd.Series(best_resid, index=out_idx, name=f"{series.name}_pw"), best_p


def compute_prewhitened_ccf(
    df: pd.DataFrame,
    cause_col: str = "d_Repo",
    effect_col: str = "d_Core_CPI_YoY",
    max_lag: int = 24,
    max_ar: int = 6,
) -> pd.DataFrame:
    """
    Compute AR-pre-whitened Pearson CCF between `cause_col(t)` and `effect_col(t+k)`.
    """
    pw_x, p_x = prewhiten_series(df[cause_col], max_ar=max_ar)
    pw_y, p_y = prewhiten_series(df[effect_col], max_ar=max_ar)

    rows = []
    for k in range(0, max_lag + 1):
        paired = pd.concat([pw_x, pw_y.shift(-k)], axis=1).dropna()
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
                "ar_cause": p_x,
                "ar_effect": p_y,
            }
        )
    return pd.DataFrame(rows)


def compute_asymmetric_ccf(
    df: pd.DataFrame,
    effect_col: str = "d_Core_CPI_YoY",
    max_lag: int = 24,
) -> pd.DataFrame:
    """
    Compare transmission lags of Repo Rate hikes (`d_Repo_Hike >= 0`) vs. cuts (`d_Repo_Cut <= 0`).
    Note: `d_Repo_Cut` is <= 0, so we negate it (`-d_Repo_Cut` = cut magnitude > 0) for
    intuitive comparison: negative r for hikes means hikes cool inflation; positive r for
    cut magnitude means cuts raise inflation.
    """
    hike = df["d_Repo"].clip(lower=0.0)
    cut_mag = (-df["d_Repo"]).clip(lower=0.0)
    effect = df[effect_col]

    rows = []
    for k in range(0, max_lag + 1):
        eff_k = effect.shift(-k)
        p_hike = pd.concat([hike, eff_k], axis=1).dropna()
        p_cut = pd.concat([cut_mag, eff_k], axis=1).dropna()

        r_hike, pv_hike = stats.pearsonr(p_hike.iloc[:, 0], p_hike.iloc[:, 1])
        r_cut, pv_cut = stats.pearsonr(p_cut.iloc[:, 0], p_cut.iloc[:, 1])
        ci_95 = 1.96 / np.sqrt(len(p_hike))

        rows.append(
            {
                "lag_months": k,
                "r_hike": float(r_hike),
                "p_hike": float(pv_hike),
                "r_cut_mag": float(r_cut),
                "p_cut_mag": float(pv_cut),
                "ci_95": float(ci_95),
                "hike_sig": bool(abs(r_hike) > ci_95),
                "cut_sig": bool(abs(r_cut) > ci_95),
            }
        )
    return pd.DataFrame(rows)


def _build_var_matrices(data: np.ndarray, p: int) -> Tuple[np.ndarray, np.ndarray]:
    """Construct design matrix X (with trailing intercept) and target Y for VAR(p)."""
    t_total, k = data.shape
    Y = data[p:, :]
    lag_blocks = [data[p - j : t_total - j, :] for j in range(1, p + 1)]
    lag_blocks.append(np.ones((t_total - p, 1)))
    X = np.hstack(lag_blocks)
    return X, Y


def fit_var(
    df: pd.DataFrame,
    cols: Sequence[str] = ("d_Repo", "d_Core_CPI_YoY"),
    max_lags: int = 12,
    fixed_lags: Optional[int] = None,
    ic: str = "aic",
) -> VARResult:
    """
    Fit a stationary VAR(p) model via equation-by-equation OLS.

    Order of `cols` matters for Cholesky orthogonalization: placing `d_Repo` first
    assumes policy changes can affect inflation contemporaneously or with a lag,
    or place `d_Core_CPI_YoY` first if monetary policy responds within the same month.
    """
    clean = df[list(cols)].dropna()
    data = clean.to_numpy(dtype=float)
    t_total, k = data.shape

    if fixed_lags is not None:
        p_candidates = [fixed_lags]
    else:
        p_candidates = list(range(1, min(max_lags, (t_total // (k + 2))) + 1))

    best_score = np.inf
    best_res: Optional[VARResult] = None

    # Evaluate ICs on a common effective sample when selecting p
    common_p = max(p_candidates)
    for p in p_candidates:
        X_ic, Y_ic = _build_var_matrices(data[common_p - p :, :], p)
        n_ic = len(Y_ic)
        B_ic, _, _, _ = np.linalg.lstsq(X_ic, Y_ic, rcond=None)
        E_ic = Y_ic - X_ic @ B_ic
        sigma_ic = (E_ic.T @ E_ic) / n_ic
        sign, logdet = np.linalg.slogdet(sigma_ic)
        if sign <= 0:
            continue
        n_params = k * (k * p + 1)
        aic = logdet + (2.0 * n_params) / n_ic
        bic = logdet + (np.log(n_ic) * n_params) / n_ic
        score = aic if ic.lower() == "aic" else bic

        if score < best_score:
            best_score = score
            # Refit on full available sample for chosen p
            X, Y = _build_var_matrices(data, p)
            n_obs = len(Y)
            B, _, _, _ = np.linalg.lstsq(X, Y, rcond=None)
            E = Y - X @ B
            dof = max(n_obs - X.shape[1], 1)
            sigma = (E.T @ E) / dof
            best_res = VARResult(
                cols=list(cols),
                lags=p,
                n_obs=n_obs,
                coefs=B.T,  # shape (k, k*p + 1)
                residuals=E,
                sigma=sigma,
                aic=float(aic),
                bic=float(bic),
            )

    if best_res is None:
        raise ValueError("Failed to fit VAR model on provided series.")
    return best_res


def granger_causality_test(
    df: pd.DataFrame,
    cause_col: str,
    effect_col: str,
    lags: int,
    other_cols: Sequence[str] = (),
) -> Dict[str, float]:
    """
    F-test for H0: lagged values of `cause_col` do not Granger-cause `effect_col`.
    """
    cols = [effect_col, cause_col, *other_cols]
    clean = df[cols].dropna()
    data = clean.to_numpy(dtype=float)
    X_full, Y = _build_var_matrices(data, lags)
    y = Y[:, 0]
    n_obs = len(y)

    # Unrestricted model
    _, resid_u, _ = _ols(X_full, y)
    rss_u = float(resid_u @ resid_u)

    # Restricted model: drop all lagged columns belonging to `cause_col` (index 1 in cols)
    k = len(cols)
    drop_indices = {j * k + 1 for j in range(lags)}
    keep_indices = [i for i in range(X_full.shape[1]) if i not in drop_indices]
    X_rest = X_full[:, keep_indices]
    _, resid_r, _ = _ols(X_rest, y)
    rss_r = float(resid_r @ resid_r)

    q = lags
    df_denom = max(n_obs - X_full.shape[1], 1)
    f_stat = ((rss_r - rss_u) / q) / max(rss_u / df_denom, 1e-12)
    p_val = float(1.0 - stats.f.cdf(f_stat, q, df_denom))
    return {
        "cause": cause_col,
        "effect": effect_col,
        "lags": int(lags),
        "f_stat": round(float(f_stat), 4),
        "p_value": round(p_val, 4),
        "significant_5pct": bool(p_val < 0.05),
    }


def _irf_matrix_sequence(coefs: np.ndarray, sigma: np.ndarray, k: int, p: int, horizon: int) -> np.ndarray:
    """Compute Cholesky-orthogonalized MA representation Phi_h @ P for h = 0..horizon."""
    P = np.linalg.cholesky(sigma)
    # Extract A_1 .. A_p (each k x k)
    A = [coefs[:, j * k : (j + 1) * k] for j in range(p)]
    phis = [np.eye(k)]
    for h in range(1, horizon + 1):
        phi_h = np.zeros((k, k))
        for j in range(1, min(h, p) + 1):
            phi_h += phis[h - j] @ A[j - 1]
        phis.append(phi_h)
    return np.array([phi @ P for phi in phis])  # shape (horizon+1, k, k)


def compute_irf(
    var_res: VARResult,
    impulse_col: str,
    response_col: str,
    horizon: int = 24,
    shock_size: Optional[float] = 0.25,
    n_boot: int = 400,
    seed: int = 42,
) -> pd.DataFrame:
    """
    Compute Cholesky-orthogonalized Impulse Response Function (IRF) with bootstrap 95% CIs.

    If `shock_size` is provided (e.g. `0.25` for a +25 bps Repo hike), responses are scaled
    from a 1-s.d. shock to that exact unit shock; otherwise a 1-s.d. orthogonal shock is used.
    """
    k = len(var_res.cols)
    p = var_res.lags
    imp_idx = var_res.cols.index(impulse_col)
    resp_idx = var_res.cols.index(response_col)

    irf_point = _irf_matrix_sequence(var_res.coefs, var_res.sigma, k, p, horizon)[:, resp_idx, imp_idx]
    P = np.linalg.cholesky(var_res.sigma)
    scale = (shock_size / P[imp_idx, imp_idx]) if shock_size is not None else 1.0
    irf_point = irf_point * scale

    # Residual bootstrap for 95% confidence intervals
    rng = np.random.default_rng(seed)
    E = var_res.residuals - var_res.residuals.mean(axis=0, keepdims=True)
    n_obs = var_res.n_obs
    intercept = var_res.coefs[:, -1]
    A = [var_res.coefs[:, j * k : (j + 1) * k] for j in range(p)]

    boot_irfs = np.zeros((n_boot, horizon + 1))
    for b in range(n_boot):
        draw_idx = rng.integers(0, n_obs, size=n_obs + p)
        sim = np.zeros((n_obs + p, k))
        for t in range(p, n_obs + p):
            val = intercept.copy()
            for j in range(1, p + 1):
                val += A[j - 1] @ sim[t - j]
            val += E[draw_idx[t]]
            sim[t] = val

        X_b, Y_b = _build_var_matrices(sim, p)
        B_b, _, _, _ = np.linalg.lstsq(X_b, Y_b, rcond=None)
        E_b = Y_b - X_b @ B_b
        sigma_b = (E_b.T @ E_b) / max(len(Y_b) - X_b.shape[1], 1)
        try:
            P_b = np.linalg.cholesky(sigma_b)
            scale_b = (shock_size / P_b[imp_idx, imp_idx]) if shock_size is not None else 1.0
            boot_irfs[b] = _irf_matrix_sequence(B_b.T, sigma_b, k, p, horizon)[:, resp_idx, imp_idx] * scale_b
        except np.linalg.LinAlgError:
            boot_irfs[b] = irf_point

    ci_low = np.percentile(boot_irfs, 2.5, axis=0)
    ci_high = np.percentile(boot_irfs, 97.5, axis=0)

    return pd.DataFrame(
        {
            "horizon": np.arange(0, horizon + 1),
            "irf": irf_point,
            "ci_lower": ci_low,
            "ci_upper": ci_high,
            "significant": (ci_low > 0) | (ci_high < 0),
        }
    )


def estimate_taylor_rule(df: pd.DataFrame, target_inflation: float = 4.0) -> pd.DataFrame:
    """
    Estimate an inertial RBI policy reaction function:
        Repo_Rate_t = c + rho * Repo_Rate_{t-1} + beta * (Inflation_t - target) + e_t
    Compares Full Sample vs. Post-FIT (Oct 2016 onward) for both Headline and Core CPI.
    """
    samples = {
        "Full Sample (2015–2026)": df,
        "Post-FIT MPC Era (2016-10+)": df.loc["2016-10-31":],
    }
    rows = []
    for sample_name, sub in samples.items():
        for infl_col in ("Headline_CPI_YoY", "Core_CPI_YoY"):
            work = pd.DataFrame(
                {
                    "repo": sub["Repo_Rate"],
                    "repo_lag": sub["Repo_Rate"].shift(1),
                    "gap": sub[infl_col] - target_inflation,
                }
            ).dropna()
            X = np.column_stack([np.ones(len(work)), work["repo_lag"], work["gap"]])
            y = work["repo"].to_numpy()
            beta, resid, s2 = _ols(X, y)
            cov = s2 * np.linalg.pinv(X.T @ X)
            se = np.sqrt(np.diag(cov))
            t_gap = beta[2] / max(se[2], 1e-12)
            p_gap = float(2.0 * (1.0 - stats.t.cdf(abs(t_gap), df=len(work) - 3)))
            r2 = 1.0 - float((resid @ resid) / np.sum((y - y.mean()) ** 2))
            long_run = (beta[2] / (1.0 - beta[1])) if beta[1] < 0.999 else np.nan
            rows.append(
                {
                    "sample": sample_name,
                    "inflation_measure": infl_col,
                    "n_obs": len(work),
                    "rho_smoothing": round(float(beta[1]), 4),
                    "beta_infl_gap": round(float(beta[2]), 4),
                    "p_val_gap": round(p_gap, 4),
                    "long_run_response": round(float(long_run), 4) if not np.isnan(long_run) else np.nan,
                    "r_squared": round(r2, 4),
                }
            )
    return pd.DataFrame(rows)


def compute_regime_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Compute descriptive & FIT-breach statistics across distinct Indian macro regimes."""
    regimes = [
        ("2015-01..2019-12 (Pre-COVID)", "2015-01-31", "2019-12-31"),
        ("2020-01..2021-12 (COVID Easing)", "2020-01-31", "2021-12-31"),
        ("2022-01..2023-12 (Tightening)", "2022-01-31", "2023-12-31"),
        ("2024-01+ (Disinfl. & Rebound)", "2024-01-31", None),
    ]
    rows = []
    for label, start, end in regimes:
        sub = df.loc[start:end] if end else df.loc[start:]
        if sub.empty:
            continue
        rows.append(
            {
                "regime": label,
                "months": len(sub),
                "headline_mean": round(float(sub["Headline_CPI_YoY"].mean()), 2),
                "core_mean": round(float(sub["Core_CPI_YoY"].mean()), 2),
                "food_std": round(float(sub["Food_CPI_YoY"].std()), 2),
                "repo_mean": round(float(sub["Repo_Rate"].mean()), 2),
                "real_repo_mean": round(float(sub["Real_Repo_Rate"].mean()), 2),
                "breaches_gt6": int((sub["Headline_CPI_YoY"] > 6.0).sum()),
            }
        )
    return pd.DataFrame(rows)


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run macro-econometric diagnostics on RBI/CPI data.")
    parser.add_argument(
        "--csv-path",
        type=Path,
        default=Path("data/processed/rbi_cpi_repo_merged_2015_2026.csv"),
        help="Path to processed merged CSV.",
    )
    parser.add_argument("--max-lag", type=int, default=24, help="Maximum lag horizon in months.")
    return parser.parse_args()


if __name__ == "__main__":
    args = _parse_args()
    df_in = pd.read_csv(args.csv_path, parse_dates=["Date"], index_col="Date")

    print("=== 1. Unit-Root & Stationarity Suite (ADF & KPSS) ===")
    print(run_stationarity_suite(df_in).to_string(index=False))

    print("\n=== 2. Pre-Whitened Cross-Correlogram (d_Repo -> d_Core_CPI_YoY) ===")
    pw_ccf = compute_prewhitened_ccf(df_in, "d_Repo", "d_Core_CPI_YoY", max_lag=args.max_lag)
    print(pw_ccf[pw_ccf["significant"]].round(4).to_string(index=False))

    print("\n=== 3. VAR(p) & Granger Causality (d_Repo <-> d_Core_CPI_YoY) ===")
    var_res = fit_var(df_in, cols=("d_Repo", "d_Core_CPI_YoY"), max_lags=12, ic="aic")
    print(f"Selected VAR lag order (AIC): p = {var_res.lags} (n_obs = {var_res.n_obs})")
    g1 = granger_causality_test(df_in, "d_Repo", "d_Core_CPI_YoY", lags=var_res.lags)
    g2 = granger_causality_test(df_in, "d_Core_CPI_YoY", "d_Repo", lags=var_res.lags)
    print(pd.DataFrame([g1, g2]).to_string(index=False))

    print("\n=== 4. Empirical Inertial Taylor Rule ===")
    print(estimate_taylor_rule(df_in).to_string(index=False))

    print("\n=== 5. Macro-Regime Summary ===")
    print(compute_regime_summary(df_in).to_string(index=False))
