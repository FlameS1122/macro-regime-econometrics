"""Macro-econometric diagnostics: ADF/KPSS, Newey-West HAC, Jordà LP, 4-var SVAR/FEVD, Taylor Rule."""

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
    cols: List[str]
    lags: int
    n_obs: int
    coefs: np.ndarray
    residuals: np.ndarray
    sigma: np.ndarray
    aic: float
    bic: float


def _ols(X: np.ndarray, y: np.ndarray) -> Tuple[np.ndarray, np.ndarray, float]:
    beta, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    return beta, resid, float((resid @ resid) / max(len(y) - X.shape[1], 1))


def newey_west_cov(X: np.ndarray, resid: np.ndarray, max_lags: Optional[int] = None) -> np.ndarray:
    n, k = X.shape
    bw = int(np.floor(4.0 * (n / 100.0) ** (2.0 / 9.0))) if max_lags is None else max_lags
    bw = max(0, min(bw, n - 2))
    XtX_inv = np.linalg.pinv(X.T @ X)
    scores = X * resid[:, None]
    omega = scores.T @ scores
    for lag in range(1, bw + 1):
        w = 1.0 - lag / (bw + 1.0)
        g = scores[lag:].T @ scores[:-lag]
        omega = omega + w * (g + g.T)
    return (n / max(n - k, 1)) * (XtX_inv @ omega @ XtX_inv)


def adf_test(series: pd.Series, max_lags: Optional[int] = None) -> Dict[str, object]:
    y = series.dropna().to_numpy(dtype=float)
    n = len(y)
    max_p = min(int(np.floor(12.0 * (n / 100.0) ** 0.25)) if max_lags is None else max_lags, max((n // 3) - 2, 0))
    dy, y_target = np.diff(y), np.diff(y)[max_p:]
    n_eff = len(y_target)
    best_aic, best_stat, best_lag = np.inf, np.nan, 0
    for p in range(max_p + 1):
        cols = [y[max_p:-1]] + [dy[max_p - j : len(dy) - j] for j in range(1, p + 1)] + [np.ones(n_eff)]
        X = np.column_stack(cols)
        beta, resid, _ = _ols(X, y_target)
        rss = float(resid @ resid)
        aic = n_eff * np.log(max(rss / n_eff, 1e-12)) + 2.0 * X.shape[1]
        if aic < best_aic:
            best_aic, best_lag = aic, p
            cov = (rss / max(n_eff - X.shape[1], 1)) * np.linalg.pinv(X.T @ X)
            best_stat = float(beta[0] / np.sqrt(max(cov[0, 0], 1e-16)))
    return {"adf_stat": round(best_stat, 4), "lags": int(best_lag), "n_obs": int(n_eff), "stationary_5pct": bool(best_stat < -2.88)}


def kpss_test(series: pd.Series, lags: Optional[int] = None) -> Dict[str, object]:
    y = series.dropna().to_numpy(dtype=float)
    n = len(y)
    bw = int(np.floor(4.0 * (n / 100.0) ** 0.25)) if lags is None else lags
    resid = y - np.mean(y)
    num = float(np.sum(np.cumsum(resid) ** 2) / (n ** 2))
    lrv = float(np.sum(resid ** 2) / n) + sum(
        2.0 * (1.0 - j / (bw + 1.0)) * float(np.sum(resid[j:] * resid[:-j]) / n) for j in range(1, bw + 1)
    )
    stat = num / max(lrv, 1e-12)
    return {"kpss_stat": round(stat, 4), "lags": int(bw), "stationary_5pct": bool(stat < 0.463)}


def run_stationarity_suite(
    df: pd.DataFrame,
    cols: Sequence[str] = ("Headline_CPI_YoY", "Core_CPI_YoY", "Repo_Rate", "d_CPI_YoY", "d_Core_CPI_YoY", "d_Repo"),
) -> pd.DataFrame:
    rows = []
    for col in [c for c in cols if c in df.columns]:
        a, k = adf_test(df[col]), kpss_test(df[col])
        rows.append({"series": col, "adf_stat": a["adf_stat"], "adf_lags": a["lags"], "adf_stationary_5pct": a["stationary_5pct"], "kpss_stat": k["kpss_stat"], "kpss_stationary_5pct": k["stationary_5pct"]})
    return pd.DataFrame(rows)


def _lag_matrix(df: pd.DataFrame, cols: Sequence[str], p_lags: int) -> pd.DataFrame:
    lag_dict = {f"{c}_lag{j}": df[c].shift(j) for c in cols for j in range(1, p_lags + 1)}
    return pd.DataFrame(lag_dict, index=df.index)


def estimate_local_projections(
    df: pd.DataFrame,
    shock_col: str = "d_Repo",
    target_col: str = "Core_CPI_YoY",
    control_cols: Sequence[str] = ("Core_CPI_YoY", "IIP_Growth_YoY", "Brent_YoY", "USD_INR_YoY"),
    horizons: int = 24,
    p_lags: int = 3,
    shock_size: float = 0.25,
    hac_lags: Optional[int] = None,
) -> pd.DataFrame:
    """Jordà (2005) Local Projections with strictly lagged controls and Newey-West HAC 90%/95% bands."""
    ctrls = [c for c in control_cols if c in df.columns]
    if shock_col not in ctrls:
        ctrls.append(shock_col)
    reg_base = pd.concat([df[shock_col].rename("shock"), _lag_matrix(df, ctrls, p_lags)], axis=1)
    y_base = df[target_col].shift(1)

    rows = []
    for h in range(horizons + 1):
        work = pd.concat([(df[target_col].shift(-h) - y_base).rename("dep"), reg_base], axis=1).dropna()
        if len(work) < work.shape[1] + 5:
            rows.append({"horizon": h, "beta": np.nan, "se_hac": np.nan, "ci90_lower": np.nan, "ci90_upper": np.nan, "ci95_lower": np.nan, "ci95_upper": np.nan, "p_value": np.nan, "n_obs": len(work), "significant_90": False, "significant_95": False})
            continue
        y = work["dep"].to_numpy(dtype=float)
        X = np.column_stack([np.ones(len(work)), work.drop(columns=["dep"]).to_numpy(dtype=float)])
        beta, resid, _ = _ols(X, y)
        cov = newey_west_cov(X, resid, max_lags=hac_lags if hac_lags is not None else max(h, 1))
        se = float(np.sqrt(max(cov[1, 1], 1e-16)))
        val, se_s = float(beta[1] * shock_size), float(se * abs(shock_size))
        p_val = float(2.0 * (1.0 - stats.t.cdf(abs(beta[1] / se), df=max(len(work) - X.shape[1], 1))))
        c90_lo, c90_hi = val - 1.6449 * se_s, val + 1.6449 * se_s
        c95_lo, c95_hi = val - 1.9600 * se_s, val + 1.9600 * se_s
        rows.append({"horizon": h, "beta": val, "se_hac": se_s, "ci90_lower": c90_lo, "ci90_upper": c90_hi, "ci95_lower": c95_lo, "ci95_upper": c95_hi, "p_value": p_val, "n_obs": int(len(work)), "significant_90": bool(c90_lo > 0 or c90_hi < 0), "significant_95": bool(c95_lo > 0 or c95_hi < 0)})
    return pd.DataFrame(rows)


def estimate_asymmetric_local_projections(
    df: pd.DataFrame,
    target_col: str = "Core_CPI_YoY",
    control_cols: Sequence[str] = ("Core_CPI_YoY", "IIP_Growth_YoY", "Brent_YoY", "USD_INR_YoY"),
    horizons: int = 24,
    p_lags: int = 3,
    shock_size: float = 0.25,
) -> pd.DataFrame:
    ctrls = [c for c in control_cols if c in df.columns]
    if "d_Repo" not in ctrls:
        ctrls.append("d_Repo")
    reg_base = pd.concat([df["d_Repo"].clip(lower=0.0).rename("hike"), (-df["d_Repo"]).clip(lower=0.0).rename("cut_mag"), _lag_matrix(df, ctrls, p_lags)], axis=1)
    y_base = df[target_col].shift(1)
    rows = []
    for h in range(horizons + 1):
        work = pd.concat([(df[target_col].shift(-h) - y_base).rename("dep"), reg_base], axis=1).dropna()
        if len(work) < work.shape[1] + 5:
            rows.append({"horizon": h, "irf_hike": np.nan, "se_hike": np.nan, "irf_cut_mag": np.nan, "se_cut_mag": np.nan, "n_obs": int(len(work))})
            continue
        y = work["dep"].to_numpy(dtype=float)
        X = np.column_stack([np.ones(len(work)), work.drop(columns=["dep"]).to_numpy(dtype=float)])
        beta, resid, _ = _ols(X, y)
        cov = newey_west_cov(X, resid, max_lags=max(h, 1))
        rows.append({"horizon": h, "irf_hike": float(beta[1] * shock_size), "se_hike": float(np.sqrt(max(cov[1, 1], 1e-16))) * abs(shock_size), "irf_cut_mag": float(beta[2] * shock_size), "se_cut_mag": float(np.sqrt(max(cov[2, 2], 1e-16))) * abs(shock_size), "n_obs": int(len(work))})
    return pd.DataFrame(rows)


def prewhiten_series(series: pd.Series, max_ar: int = 6) -> Tuple[pd.Series, int]:
    s = series.dropna()
    y = s.to_numpy(dtype=float)
    n = len(y)
    max_p = min(max_ar, max((n // 4) - 1, 0))
    best_aic, best_p, best_resid = np.inf, 0, y - np.mean(y)
    eff_n, y_eff = n - max_p, y[max_p:]
    for p in range(max_p + 1):
        X = np.column_stack([y[max_p - j : n - j] for j in range(1, p + 1)] + [np.ones(eff_n)])
        _, resid, _ = _ols(X, y_eff)
        aic = eff_n * np.log(max(float(resid @ resid) / eff_n, 1e-12)) + 2.0 * X.shape[1]
        if aic < best_aic:
            best_aic, best_p, best_resid = aic, p, resid
    return pd.Series(best_resid, index=s.index[max_p:], name=f"{series.name}_pw"), best_p


def compute_prewhitened_ccf(df: pd.DataFrame, cause_col: str = "d_Repo", effect_col: str = "d_Core_CPI_YoY", max_lag: int = 24, max_ar: int = 6) -> pd.DataFrame:
    pw_x, p_x = prewhiten_series(df[cause_col], max_ar=max_ar)
    pw_y, p_y = prewhiten_series(df[effect_col], max_ar=max_ar)
    rows = []
    for k in range(max_lag + 1):
        paired = pd.concat([pw_x, pw_y.shift(-k)], axis=1).dropna()
        r_val, p_val = stats.pearsonr(paired.iloc[:, 0], paired.iloc[:, 1])
        ci = 1.96 / np.sqrt(len(paired))
        rows.append({"lag_months": k, "pearson_r": float(r_val), "p_value": float(p_val), "n_obs": len(paired), "ci_95": float(ci), "significant": bool(abs(r_val) > ci), "ar_cause": p_x, "ar_effect": p_y})
    return pd.DataFrame(rows)


def _safe_pearsonr(x: pd.Series, y: pd.Series) -> Tuple[float, float]:
    if x.nunique() < 2 or y.nunique() < 2:
        return np.nan, np.nan
    r_val, p_val = stats.pearsonr(x, y)
    return float(r_val), float(p_val)


def compute_asymmetric_ccf(df: pd.DataFrame, effect_col: str = "d_Core_CPI_YoY", max_lag: int = 24) -> pd.DataFrame:
    hike, cut_mag = df["d_Repo"].clip(lower=0.0), (-df["d_Repo"]).clip(lower=0.0)
    rows = []
    for k in range(max_lag + 1):
        eff_k = df[effect_col].shift(-k)
        ph, pc = pd.concat([hike, eff_k], axis=1).dropna(), pd.concat([cut_mag, eff_k], axis=1).dropna()
        rh, pvh = _safe_pearsonr(ph.iloc[:, 0], ph.iloc[:, 1])
        rc, pvc = _safe_pearsonr(pc.iloc[:, 0], pc.iloc[:, 1])
        ci = 1.96 / np.sqrt(len(ph))
        rows.append({"lag_months": k, "r_hike": rh, "p_hike": pvh, "r_cut_mag": rc, "p_cut_mag": pvc, "ci_95": float(ci), "hike_sig": bool(not np.isnan(rh) and abs(rh) > ci), "cut_sig": bool(not np.isnan(rc) and abs(rc) > ci)})
    return pd.DataFrame(rows)


def _build_var_matrices(data: np.ndarray, p: int) -> Tuple[np.ndarray, np.ndarray]:
    t = len(data)
    return np.hstack([data[p - j : t - j] for j in range(1, p + 1)] + [np.ones((t - p, 1))]), data[p:]


def fit_var(df: pd.DataFrame, cols: Sequence[str] = ("IIP_Growth_YoY", "Core_CPI_YoY", "Brent_YoY", "Repo_Rate"), max_lags: int = 12, fixed_lags: Optional[int] = None, ic: str = "aic") -> VARResult:
    data = df[list(cols)].dropna().to_numpy(dtype=float)
    t_total, k = data.shape
    p_list = [fixed_lags] if fixed_lags else list(range(1, min(max_lags, max((t_total // (k + 2)) - 1, 1)) + 1))
    common_p, best_score, best_res = max(p_list), np.inf, None
    for p in p_list:
        X_ic, Y_ic = _build_var_matrices(data[common_p - p :], p)
        B_ic = np.linalg.lstsq(X_ic, Y_ic, rcond=None)[0]
        E_ic = Y_ic - X_ic @ B_ic
        sign, logdet = np.linalg.slogdet((E_ic.T @ E_ic) / len(Y_ic))
        if sign <= 0:
            continue
        np_ = k * (k * p + 1)
        aic, bic = logdet + (2.0 * np_) / len(Y_ic), logdet + (np.log(len(Y_ic)) * np_) / len(Y_ic)
        score = aic if ic.lower() == "aic" else bic
        if score < best_score:
            best_score = score
            X, Y = _build_var_matrices(data, p)
            B = np.linalg.lstsq(X, Y, rcond=None)[0]
            E = Y - X @ B
            best_res = VARResult(list(cols), p, len(Y), B.T, E, (E.T @ E) / max(len(Y) - X.shape[1], 1), float(aic), float(bic))
    if best_res is None:
        raise ValueError("Failed to fit VAR model.")
    return best_res


def granger_causality_test(df: pd.DataFrame, cause_col: str, effect_col: str, lags: int, other_cols: Sequence[str] = ()) -> Dict[str, object]:
    cols = [effect_col, cause_col, *other_cols]
    X_u, Y = _build_var_matrices(df[cols].dropna().to_numpy(dtype=float), lags)
    y = Y[:, 0]
    rss_u = float(np.sum(_ols(X_u, y)[1] ** 2))
    drop = {j * len(cols) + 1 for j in range(lags)}
    rss_r = float(np.sum(_ols(X_u[:, [i for i in range(X_u.shape[1]) if i not in drop]], y)[1] ** 2))
    df_d = max(len(y) - X_u.shape[1], 1)
    f_stat = ((rss_r - rss_u) / lags) / max(rss_u / df_d, 1e-12)
    p_val = float(1.0 - stats.f.cdf(f_stat, lags, df_d))
    return {"cause": cause_col, "effect": effect_col, "lags": int(lags), "f_stat": round(float(f_stat), 4), "p_value": round(p_val, 4), "significant_5pct": bool(p_val < 0.05)}


def _irf_matrix_sequence(coefs: np.ndarray, sigma: np.ndarray, k: int, p: int, horizon: int) -> np.ndarray:
    P = np.linalg.cholesky(sigma)
    A = [coefs[:, j * k : (j + 1) * k] for j in range(p)]
    phis = [np.eye(k)]
    for h in range(1, horizon + 1):
        phis.append(sum((phis[h - j] @ A[j - 1] for j in range(1, min(h, p) + 1)), np.zeros((k, k))))
    return np.array([phi @ P for phi in phis])


def compute_irf(var_res: VARResult, impulse_col: str, response_col: str, horizon: int = 24, shock_size: Optional[float] = 0.25, n_boot: int = 400, seed: int = 42) -> pd.DataFrame:
    k, p = len(var_res.cols), var_res.lags
    imp_i, resp_i = var_res.cols.index(impulse_col), var_res.cols.index(response_col)
    P = np.linalg.cholesky(var_res.sigma)
    scale = (shock_size / P[imp_i, imp_i]) if shock_size is not None else 1.0
    irf_pt = _irf_matrix_sequence(var_res.coefs, var_res.sigma, k, p, horizon)[:, resp_i, imp_i] * scale

    rng = np.random.default_rng(seed)
    E = var_res.residuals - var_res.residuals.mean(axis=0, keepdims=True)
    n_obs, intercept = var_res.n_obs, var_res.coefs[:, -1]
    A = [var_res.coefs[:, j * k : (j + 1) * k] for j in range(p)]
    boot = np.zeros((n_boot, horizon + 1))
    for b in range(n_boot):
        idx = rng.integers(0, n_obs, size=n_obs + p)
        sim = np.zeros((n_obs + p, k))
        for t in range(p, n_obs + p):
            sim[t] = intercept + sum(A[j - 1] @ sim[t - j] for j in range(1, p + 1)) + E[idx[t]]
        Xb, Yb = _build_var_matrices(sim, p)
        Bb = np.linalg.lstsq(Xb, Yb, rcond=None)[0]
        Eb = Yb - Xb @ Bb
        sb = (Eb.T @ Eb) / max(len(Yb) - Xb.shape[1], 1)
        try:
            sb_scale = (shock_size / np.linalg.cholesky(sb)[imp_i, imp_i]) if shock_size is not None else 1.0
            boot[b] = _irf_matrix_sequence(Bb.T, sb, k, p, horizon)[:, resp_i, imp_i] * sb_scale
        except np.linalg.LinAlgError:
            boot[b] = irf_pt
    lo, hi = np.percentile(boot, 2.5, axis=0), np.percentile(boot, 97.5, axis=0)
    return pd.DataFrame({"horizon": np.arange(horizon + 1), "irf": irf_pt, "ci_lower": lo, "ci_upper": hi, "significant": (lo > 0) | (hi < 0)})


def compute_fevd(var_res: VARResult, response_col: str, horizon: int = 24) -> pd.DataFrame:
    k, p = len(var_res.cols), var_res.lags
    theta = _irf_matrix_sequence(var_res.coefs, var_res.sigma, k, p, horizon)
    cum_sq = np.cumsum(theta[:, var_res.cols.index(response_col), :] ** 2, axis=0)
    out = pd.DataFrame((cum_sq / np.maximum(cum_sq.sum(axis=1, keepdims=True), 1e-12)) * 100.0, columns=var_res.cols)
    out.insert(0, "horizon", np.arange(horizon + 1))
    return out


def estimate_taylor_rule(df: pd.DataFrame, target_inflation: float = 4.0, output_gap_col: Optional[str] = "IIP_Output_Gap") -> pd.DataFrame:
    samples = {"Full Sample (2015–2026)": df, "Pre-FIT (2015-01..2016-09)": df.loc[: "2016-09-30"], "Post-FIT MPC Era (2016-10+)": df.loc["2016-10-31":]}
    has_gap = output_gap_col is not None and output_gap_col in df.columns
    rows = []
    for name, sub in samples.items():
        if len(sub) < 15:
            continue
        for infl in ("Headline_CPI_YoY", "Core_CPI_YoY"):
            d = {"repo": sub["Repo_Rate"], "repo_lag": sub["Repo_Rate"].shift(1), "infl_gap": sub[infl] - target_inflation}
            if has_gap:
                d["out_gap"] = sub[output_gap_col]
            work = pd.DataFrame(d).dropna()
            cols = ["repo_lag", "infl_gap"] + (["out_gap"] if has_gap else [])
            X = np.column_stack([np.ones(len(work)), work[cols].to_numpy(dtype=float)])
            y = work["repo"].to_numpy(dtype=float)
            beta, resid, _ = _ols(X, y)
            cov = newey_west_cov(X, resid)
            rho, b_pi, b_y = float(beta[1]), float(beta[2]), float(beta[3]) if has_gap else 0.0
            r2 = 1.0 - float((resid @ resid) / max(np.sum((y - y.mean()) ** 2), 1e-12))
            if rho < 0.995:
                den = 1.0 - rho
                phi_pi, phi_y = b_pi / den, (b_y / den) if has_gap else np.nan
                grad = np.zeros(X.shape[1])
                grad[1], grad[2] = b_pi / (den ** 2), 1.0 / den
                se_phi = float(np.sqrt(max(grad @ cov @ grad, 1e-16)))
                p_gt1 = float(1.0 - stats.t.cdf((phi_pi - 1.0) / se_phi, df=max(len(work) - X.shape[1], 1)))
            else:
                phi_pi = phi_y = se_phi = p_gt1 = np.nan
            rows.append({"sample": name, "inflation_measure": infl, "n_obs": len(work), "rho_smoothing": round(rho, 4), "beta_infl_gap": round(b_pi, 4), "phi_pi_long_run": round(float(phi_pi), 4) if not np.isnan(phi_pi) else np.nan, "se_phi_pi": round(float(se_phi), 4) if not np.isnan(se_phi) else np.nan, "p_val_phi_pi_gt_1": round(float(p_gt1), 4) if not np.isnan(p_gt1) else np.nan, "taylor_principle_holds": bool(not np.isnan(phi_pi) and phi_pi > 1.0 and p_gt1 < 0.10), "phi_y_output_gap": round(float(phi_y), 4) if not np.isnan(phi_y) else np.nan, "r_squared": round(r2, 4)})
    return pd.DataFrame(rows)


def estimate_pass_through(df: pd.DataFrame, horizons: Sequence[int] = (0, 1, 3, 6, 12, 14, 18), p_lags: int = 3) -> pd.DataFrame:
    targets = [
        ("WACR", "Stage 1: Money Market (WACR)", ("WACR", "Repo_Rate")),
        ("GSec_10Y", "Stage 1b: Bond Market (10Y G-Sec)", ("GSec_10Y", "WACR", "Repo_Rate")),
        ("Core_CPI_YoY", "Stage 2: Real Economy (Core CPI YoY)", ("Core_CPI_YoY", "IIP_Growth_YoY", "Brent_YoY", "USD_INR_YoY")),
    ]
    rows = []
    for col, label, ctrls in targets:
        if col not in df.columns:
            continue
        lp = estimate_local_projections(df, "d_Repo", col, ctrls, max(horizons), p_lags, shock_size=1.0)
        for _, r in lp[lp["horizon"].isin(horizons)].iterrows():
            rows.append({"stage": label, "target": col, "horizon_months": int(r["horizon"]), "pass_through_per_100bps": round(float(r["beta"]), 4), "se_hac": round(float(r["se_hac"]), 4), "p_value": round(float(r["p_value"]), 4), "significant_90": bool(r["significant_90"])})
    return pd.DataFrame(rows)


def compute_regime_summary(df: pd.DataFrame) -> pd.DataFrame:
    regimes = [("2015-01..2019-12 (Pre-COVID)", "2015-01-31", "2019-12-31"), ("2020-01..2021-12 (COVID Easing)", "2020-01-31", "2021-12-31"), ("2022-01..2023-12 (Tightening)", "2022-01-31", "2023-12-31"), ("2024-01+ (Disinfl. & Rebound)", "2024-01-31", None)]
    rows = []
    for label, s, e in regimes:
        sub = df.loc[s:e] if e else df.loc[s:]
        if not sub.empty:
            rows.append({"regime": label, "months": len(sub), "headline_mean": round(float(sub["Headline_CPI_YoY"].mean()), 2), "core_mean": round(float(sub["Core_CPI_YoY"].mean()), 2), "food_std": round(float(sub["Food_CPI_YoY"].std()), 2), "repo_mean": round(float(sub["Repo_Rate"].mean()), 2), "real_repo_mean": round(float(sub["Real_Repo_Rate"].mean()), 2), "breaches_gt6": int((sub["Headline_CPI_YoY"] > 6.0).sum())})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv-path", type=Path, default=Path("datasets/processed/rbi_macro_panel_2015_2026.csv"))
    ap.add_argument("--max-lag", type=int, default=24)
    args = ap.parse_args()
    df_in = pd.read_csv(args.csv_path, parse_dates=["Date"], index_col="Date")
    print("=== 1. Stationarity ===\n", run_stationarity_suite(df_in).to_string(index=False))
    print("\n=== 2. Jorda LP (+25 bps Repo -> Core CPI) ===\n", estimate_local_projections(df_in, horizons=args.max_lag).iloc[[0, 3, 6, 10, 12, 14, 18, 24]].round(4).to_string(index=False))
    svar = fit_var(df_in, max_lags=6, ic="aic")
    print(f"\n=== 3. 4-Var SVAR({svar.lags}) FEVD ===\n", compute_fevd(svar, "Core_CPI_YoY", args.max_lag).iloc[[1, 6, 12, 18, 24]].round(2).to_string(index=False))
    print("\n=== 4. Pass-Through (+100 bps) ===\n", estimate_pass_through(df_in).to_string(index=False))
    print("\n=== 5. Taylor Rule ===\n", estimate_taylor_rule(df_in).to_string(index=False))
