export type ViewId =
  | "overview"
  | "decomposition"
  | "transmission"
  | "local-projections"
  | "svar-passthrough";

export type DateWindowId = "full" | "pre-covid" | "post-covid";
export type ShockBps = 25 | 50 | 100;

export interface ViewMeta {
  id: ViewId;
  num: string;
  label: string;
  watermark: string;
  shortDesc: string;
  keyMetric: string;
  takeaway: string;
}

export interface MacroMetadata {
  months_total: number;
  panel_months: number;
  start_date: string;
  end_date: string;
  panel_end_date: string;
  latest_repo_rate: number;
  latest_headline_cpi: number;
  latest_core_cpi: number;
  headline_mean: number;
  headline_std: number;
  core_mean: number;
  core_std: number;
  food_std: number;
  food_min: number;
  food_max: number;
  repo_mean: number;
  real_rate_mean: number;
  real_rate_min: number;
  breaches_gt6: number;
  breaches_lt2: number;
  peak_cpi_value: number;
  peak_cpi_label: string;
  low_cpi_value: number;
  low_cpi_label: string;
  peak_ccf_lag: number;
  peak_ccf_r: number;
  peak_ccf_p: number;
  svar_lags: number;
  svar_fevd_repo_h24: number;
}

export interface MacroSeriesPoint {
  date: string;
  label: string;
  Headline_CPI_YoY: number;
  Food_CPI_YoY: number;
  Fuel_CPI_YoY: number;
  Core_CPI_YoY: number;
  Repo_Rate: number;
  WACR: number;
  GSec_10Y: number;
  USD_INR: number;
  Brent_Crude: number;
  Real_Repo_Rate: number;
  Core_Real_Repo_Rate: number;
  d_Repo: number;
  d_CPI_YoY: number;
  d_Core_CPI_YoY: number;
  CPI_Base_Year: number;
  IIP_Growth_YoY: number | null;
  IIP_Output_Gap: number | null;
}

export interface CcfPoint {
  lag_months: number;
  pearson_r: number | null;
  p_value: number | null;
  n_obs: number;
  ci_95: number;
  significant: boolean;
}

export interface LpPoint {
  horizon: number;
  beta: number;
  se_hac: number;
  ci90_lower: number;
  ci90_upper: number;
  ci95_lower: number;
  ci95_upper: number;
  p_value: number;
  n_obs: number;
  significant_90: boolean;
  significant_95: boolean;
}

export interface AsymLpPoint {
  horizon: number;
  irf_hike: number;
  se_hike: number;
  irf_cut_mag: number;
  se_cut_mag: number;
  ci90_hike_lower: number;
  ci90_hike_upper: number;
  ci90_cut_lower: number;
  ci90_cut_upper: number;
  n_obs: number;
}

export interface SvarIrfPoint {
  horizon: number;
  irf: number;
  ci_lower: number;
  ci_upper: number;
  significant: boolean;
}

export interface SvarFevdPoint {
  horizon: number;
  IIP_Growth_YoY: number;
  Core_CPI_YoY: number;
  Brent_YoY: number;
  Repo_Rate: number;
}

export interface PassThroughPoint {
  stage: string;
  target: "WACR" | "GSec_10Y" | "Core_CPI_YoY";
  horizon_months: number;
  pass_through_per_100bps: number;
  se_hac: number;
  p_value: number;
  significant_90: boolean;
}

export interface StationarityRow {
  series: string;
  adf_stat: number;
  adf_lags: number;
  adf_stationary_5pct: boolean;
  kpss_stat: number;
  kpss_stationary_5pct: boolean;
}

export interface TaylorRuleRow {
  sample: string;
  inflation_measure: string;
  n_obs: number;
  rho_smoothing: number;
  beta_infl_gap: number;
  phi_pi_long_run: number | null;
  se_phi_pi: number | null;
  p_val_phi_pi_gt_1: number | null;
  taylor_principle_holds: boolean;
  phi_y_output_gap: number | null;
  r_squared: number;
}

export interface RegimeRow {
  regime: string;
  months: number;
  headline_mean: number;
  core_mean: number;
  food_std: number;
  repo_mean: number;
  real_repo_mean: number;
  breaches_gt6: number;
}

export interface MacroResultsPayload {
  metadata: MacroMetadata;
  series: MacroSeriesPoint[];
  ccf_headline: CcfPoint[];
  ccf_core: CcfPoint[];
  ccf_core_prewhitened: CcfPoint[];
  lp_core: LpPoint[];
  lp_headline: LpPoint[];
  lp_asymmetric: AsymLpPoint[];
  svar_irf: SvarIrfPoint[];
  svar_fevd: SvarFevdPoint[];
  pass_through: PassThroughPoint[];
  stationarity: StationarityRow[];
  taylor_rule: TaylorRuleRow[];
  regimes: RegimeRow[];
}
