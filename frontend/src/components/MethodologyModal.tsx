import React, { useEffect, useMemo } from "react";
import { AnimatePresence, motion } from "framer-motion";
import katex from "katex";
import { X } from "lucide-react";
import type { StationarityRow, TaylorRuleRow } from "../types";

interface MethodologyModalProps {
  open: boolean;
  onClose: () => void;
  stationarity: StationarityRow[];
  taylorRule: TaylorRuleRow[];
}

const MathBlock: React.FC<{ tex: string; accent?: "crimson" | "default" }> = ({
  tex,
  accent = "default",
}) => {
  const html = useMemo(
    () => katex.renderToString(tex, { displayMode: true, throwOnError: false }),
    [tex]
  );
  return (
    <div
      className={`katex-box mt-3 overflow-x-auto border px-3.5 py-2.5 ${
        accent === "crimson"
          ? "border-[#E63946]/30 bg-[#E63946]/[0.04]"
          : "border-white/10 bg-white/[0.02]"
      }`}
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
};

export const MethodologyModal: React.FC<MethodologyModalProps> = ({
  open,
  onClose,
  stationarity,
  taylorRule,
}) => {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          role="dialog"
          aria-modal="true"
          aria-label="Econometric Methodology"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.22 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 px-4 py-6 backdrop-blur-sm"
          onClick={onClose}
        >
          <motion.div
            initial={{ opacity: 0, scale: 0.97, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.97, y: 8 }}
            transition={{ type: "spring", stiffness: 300, damping: 28 }}
            className="max-h-[90vh] w-full max-w-5xl overflow-y-auto border-2 border-[#F5F2EB]/30 bg-[#0B0B0D] p-6 shadow-[8px_8px_0_#FF2E4C] md:p-8"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-start justify-between border-b-2 border-white/15 pb-4">
              <div>
                <div className="inline-block bg-[#FF2E4C] px-2 py-0.5 font-mono text-[10px] font-bold uppercase tracking-[0.15em] text-white">
                  TECHNICAL SPECIFICATION // ECONOMETRIC ENGINE
                </div>
                <h2 className="mt-2 font-display text-3xl font-extrabold tracking-tight text-white">
                  METHODOLOGY &amp; IDENTIFICATION
                </h2>
              </div>
              <button
                type="button"
                onClick={onClose}
                aria-label="Close methodology modal"
                className="flex h-8 w-8 items-center justify-center border-2 border-[#F5F2EB]/40 text-[#F5F2EB] transition hover:border-[#D4FF00] hover:text-[#D4FF00]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-6 grid gap-6 md:grid-cols-2">
              <section className="border-l border-white/15 pl-4">
                <div className="mono-label text-white/90">
                  01 // WITHIN-BASE YOY &amp; CORE IDENTITY
                </div>
                <MathBlock
                  tex={String.raw`\begin{aligned}
\pi_t &= \left(\frac{\mathrm{CPI}_t}{\mathrm{CPI}_{t-12}} - 1\right) \times 100 \\
\mathrm{Core}_{2012} &= \frac{H - 0.4586\,F - 0.0684\,FL}{0.4730} \\
\mathrm{Core}_{2024} &= \frac{H - 0.3675\,F - 0.10205\,FE}{0.5304}
\end{aligned}`}
                />
                <p className="mt-2.5 text-xs leading-relaxed text-[#8A8A93]">
                  Inflation rates are computed strictly inside Base 2012=100
                  (2015–2025) and Base 2024=100 (2026) using official MoSPI/RBI
                  basket weights (H: Headline, F: Food, FL: Fuel &amp; Light, FE:
                  Electricity &amp; Transport Fuel) to eliminate artificial index
                  breaks at the base transition.
                </p>
              </section>

              <section className="border-l border-[#E63946]/60 pl-4">
                <div className="mono-label text-[#E63946]">
                  02 // JORDÀ LOCAL PROJECTIONS (HAC)
                </div>
                <MathBlock
                  accent="crimson"
                  tex={String.raw`\begin{aligned}
\pi_{t+h}^{\mathrm{core}} - \pi_{t-1}^{\mathrm{core}}
&= \alpha_h + \beta_h\,\Delta\mathrm{Repo}_t + \sum_{j=1}^{p} \gamma_{h,j}\,X_{t-j} + \varepsilon_{t+h} \\
\widehat{V}_{\mathrm{HAC}} &= \frac{n}{n-k}\left(X'X\right)^{-1} \widehat{S}_{\mathrm{NW}} \left(X'X\right)^{-1} \\
\widehat{S}_{\mathrm{NW}} &= \Omega_0 + \sum_{\ell=1}^{L}\left(1 - \frac{\ell}{L+1}\right)\left(\Omega_\ell + \Omega_\ell'\right)
\end{aligned}`}
                />
                <p className="mt-2.5 text-xs leading-relaxed text-[#8A8A93]">
                  Direct horizon-by-horizon OLS for h = 0..24 months with p = 3
                  strictly lagged controls (Core CPI, MoSPI IIP Growth, Brent YoY,
                  USD/INR YoY, ΔRepo) and Newey-West Bartlett HAC covariance with
                  bandwidth L = max(h, 1).
                </p>
              </section>

              <section className="border-l border-white/15 pl-4">
                <div className="mono-label text-white/90">
                  03 // 4-VARIABLE CHOLESKY SVAR
                </div>
                <MathBlock
                  tex={String.raw`\begin{aligned}
\mathbf{Y}_t &= \begin{bmatrix} \mathrm{IIP}_t^{\mathrm{YoY}} & \pi_t^{\mathrm{core}} & \mathrm{Brent}_t^{\mathrm{YoY}} & \mathrm{Repo}_t \end{bmatrix}' \\
\mathbf{Y}_t &= \mathbf{c} + \sum_{j=1}^{p} A_j \mathbf{Y}_{t-j} + P\,\mathbf{u}_t, \qquad \Sigma_\varepsilon = P P'
\end{aligned}`}
                />
                <p className="mt-2.5 text-xs leading-relaxed text-[#8A8A93]">
                  AIC-selected VAR(2) identified recursively via lower-triangular
                  Cholesky decomposition P = chol(&Sigma;<sub>&epsilon;</sub>).
                  Ordering Policy Repo last lets the RBI react contemporaneously
                  while output and Core CPI respond with a 1-month lag (400
                  bootstrap draws).
                </p>
              </section>

              <section className="border-l border-white/15 pl-4">
                <div className="mono-label text-white/90">
                  04 // INERTIAL TAYLOR RULE
                </div>
                <MathBlock
                  tex={String.raw`\begin{aligned}
\mathrm{Repo}_t &= c + \rho\,\mathrm{Repo}_{t-1} + \beta_\pi(\pi_t - 4.0) + \beta_y\,y_t + \varepsilon_t \\
\phi_\pi &= \frac{\beta_\pi}{1 - \rho}, \qquad \phi_y = \frac{\beta_y}{1 - \rho}
\end{aligned}`}
                />
                <p className="mt-2.5 text-xs leading-relaxed text-[#8A8A93]">
                  Estimated with HP-filtered log IIP output gap y<sub>t</sub> (&lambda;
                  = 14,400) and HAC covariance. Long-run multiplier{" "}
                  &phi;<sub>&pi;</sub> is suppressed when &rho; &ge; 0.995 to
                  avoid an explosive denominator.
                </p>
              </section>
            </div>

            {/* Stationarity & Taylor Rule live tables */}
            <div className="mt-7 border-t border-white/10 pt-5">
              <div className="mono-label mb-3 text-[#8A8A93]">
                ADF &amp; KPSS STATIONARITY SUITE (5% CRITICAL: ADF &lt; −2.88 · KPSS &lt; 0.463)
              </div>
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left font-mono text-xs tabular-nums">
                  <thead>
                    <tr className="border-b border-white/10 text-[#8A8A93]">
                      <th className="py-2 pr-4 font-medium">SERIES</th>
                      <th className="py-2 pr-4 font-medium">ADF STAT</th>
                      <th className="py-2 pr-4 font-medium">LAGS</th>
                      <th className="py-2 pr-4 font-medium">KPSS STAT</th>
                      <th className="py-2 font-medium">ORDER</th>
                    </tr>
                  </thead>
                  <tbody>
                    {stationarity.map((row) => (
                      <tr
                        key={row.series}
                        className="border-b border-white/5 text-[#F4F4F6]"
                      >
                        <td className="py-1.5 pr-4">{row.series}</td>
                        <td className="py-1.5 pr-4">{row.adf_stat.toFixed(4)}</td>
                        <td className="py-1.5 pr-4">{row.adf_lags}</td>
                        <td className="py-1.5 pr-4">{row.kpss_stat.toFixed(4)}</td>
                        <td className="py-1.5">
                          <span
                            className={
                              row.adf_stationary_5pct && row.kpss_stationary_5pct
                                ? "text-emerald-400"
                                : "text-[#E63946]"
                            }
                          >
                            {row.adf_stationary_5pct && row.kpss_stationary_5pct
                              ? "I(0) STATIONARY"
                              : "I(1) / PERSISTENT"}
                          </span>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            <div className="mt-6 border-t border-white/10 pt-5">
              <div className="mono-label mb-3 text-[#8A8A93]">
                INERTIAL TAYLOR RULE ESTIMATES (FIT TARGET = 4.0%)
              </div>
              <div className="overflow-x-auto">
                <table className="w-full border-collapse text-left font-mono text-xs tabular-nums">
                  <thead>
                    <tr className="border-b border-white/10 text-[#8A8A93]">
                      <th className="py-2 pr-3 font-medium">SAMPLE</th>
                      <th className="py-2 pr-3 font-medium">GAUGE</th>
                      <th className="py-2 pr-3 font-medium">N</th>
                      <th className="py-2 pr-3 font-medium">ρ SMOOTH</th>
                      <th className="py-2 pr-3 font-medium">β_π</th>
                      <th className="py-2 pr-3 font-medium">φ_π</th>
                      <th className="py-2 font-medium">R²</th>
                    </tr>
                  </thead>
                  <tbody>
                    {taylorRule.map((r) => (
                      <tr
                        key={`${r.sample}-${r.inflation_measure}`}
                        className="border-b border-white/5 text-[#F4F4F6]"
                      >
                        <td className="py-1.5 pr-3">{r.sample}</td>
                        <td className="py-1.5 pr-3 text-[#8A8A93]">
                          {r.inflation_measure}
                        </td>
                        <td className="py-1.5 pr-3">{r.n_obs}</td>
                        <td className="py-1.5 pr-3">{r.rho_smoothing.toFixed(4)}</td>
                        <td className="py-1.5 pr-3">{r.beta_infl_gap.toFixed(4)}</td>
                        <td className="py-1.5 pr-3">
                          {r.phi_pi_long_run === null
                            ? "—"
                            : r.phi_pi_long_run.toFixed(4)}
                        </td>
                        <td className="py-1.5">{r.r_squared.toFixed(4)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};
