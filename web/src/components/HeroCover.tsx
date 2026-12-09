import React, { useCallback, useRef } from "react";
import { motion, useMotionValue, useSpring } from "framer-motion";
import { ArrowRight, Menu } from "lucide-react";
import type { MacroResultsPayload } from "../types";
import { HeroCurveCanvas } from "./HeroCurveCanvas";

interface HeroCoverProps {
  data: MacroResultsPayload;
  activeMonths: number;
  onEnterExplorer: (chapterIdx?: number) => void;
  onOpenDrawer: () => void;
  onOpenMethodology: () => void;
}

export const HeroCover: React.FC<HeroCoverProps> = ({
  data,
  activeMonths,
  onEnterExplorer,
  onOpenDrawer,
  onOpenMethodology,
}) => {
  const touchStartY = useRef<number | null>(null);

  const rawX = useMotionValue(0);
  const rawY = useMotionValue(0);
  const wmX = useSpring(rawX, { stiffness: 75, damping: 24 });
  const wmY = useSpring(rawY, { stiffness: 75, damping: 24 });

  const handleMouseMove = useCallback(
    (e: React.MouseEvent<HTMLDivElement>) => {
      const nx = (e.clientX / window.innerWidth - 0.5) * 2;
      const ny = (e.clientY / window.innerHeight - 0.5) * 2;
      rawX.set(-nx * 18);
      rawY.set(-ny * 10);
    },
    [rawX, rawY]
  );

  const handleTouchStart = (e: React.TouchEvent<HTMLDivElement>) => {
    touchStartY.current = e.touches[0]?.clientY ?? null;
  };

  const handleTouchEnd = (e: React.TouchEvent<HTMLDivElement>) => {
    if (touchStartY.current === null) return;
    const endY = e.changedTouches[0]?.clientY ?? touchStartY.current;
    if (touchStartY.current - endY > 40) {
      onEnterExplorer(0);
    }
    touchStartY.current = null;
  };

  const m = data.metadata;
  const lp18 = data.lp_core.find((r) => r.horizon === 18);

  const tickerItems = [
    {
      label: "PEAK CPI",
      value: `${m.peak_cpi_value.toFixed(2)}% ${m.peak_cpi_label}`,
      chapter: 0,
      color: "text-[#FF2E4C]",
    },
    {
      label: "CORE LAG",
      value: `${m.peak_ccf_lag}M (r = ${m.peak_ccf_r.toFixed(4)})`,
      chapter: 2,
      color: "text-[#D4FF00]",
    },
    {
      label: "JORDÀ LP H=18M",
      value: `${(lp18?.beta ?? -0.4875).toFixed(2)} PP`,
      chapter: 3,
      color: "text-[#00E5FF]",
    },
    {
      label: "SVAR FEVD H=24M",
      value: `${m.svar_fevd_repo_h24.toFixed(2)}%`,
      chapter: 4,
      color: "text-[#F5F2EB]",
    },
  ];

  return (
    <motion.div
      key="hero-cover"
      onMouseMove={handleMouseMove}
      onTouchStart={handleTouchStart}
      onTouchEnd={handleTouchEnd}
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.4 }}
      className="street-canvas relative flex h-screen w-screen flex-col justify-between overflow-hidden text-[#F5F2EB]"
    >
      {/* Kinetic 60fps 3D street-art geometric canvas */}
      <motion.div
        className="pointer-events-none absolute inset-0 z-0"
        initial={{ scale: 0.98, opacity: 0 }}
        animate={{ scale: 1, opacity: 1 }}
        exit={{ scale: 1.07, opacity: 0 }}
        transition={{ duration: 0.52, ease: [0.22, 1, 0.36, 1] }}
      >
        <HeroCurveCanvas series={data.series} />
      </motion.div>

      {/* Asymmetric Bauhaus / Street-Art Geometric Side Stripe (non-bento structural accent) */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute left-0 top-0 z-[2] hidden h-full w-2.5 flex-col md:flex"
      >
        <div className="h-[34%] w-full bg-[#FF2E4C]" />
        <div className="h-[18%] w-full bg-[#D4FF00]" />
        <div className="h-[24%] w-full bg-[#00E5FF]" />
        <div className="flex-1 bg-white/10" />
      </div>

      {/* Giant inverse-parallax stroked street watermark */}
      <motion.div
        aria-hidden="true"
        style={{ x: wmX, y: wmY }}
        exit={{ opacity: 0, scale: 1.05 }}
        transition={{ duration: 0.45 }}
        className="pointer-events-none absolute inset-0 z-[3] flex items-center justify-center select-none"
      >
        <div
          className="font-display font-extrabold uppercase tracking-[-0.04em] text-transparent whitespace-nowrap"
          style={{
            fontSize: "19vw",
            lineHeight: 0.84,
            WebkitTextStroke: "1.5px rgba(255,255,255,0.06)",
          }}
        >
          RBI // 26
        </div>
      </motion.div>

      {/* Top Street-Poster Chrome */}
      <header className="relative z-20 flex items-center justify-between px-6 pt-5 md:px-12 md:pt-7">
        <div className="flex items-center gap-3.5">
          <button
            type="button"
            onClick={onOpenDrawer}
            aria-label="Open command drawer"
            className="flex h-9 w-9 items-center justify-center border-2 border-[#F5F2EB] bg-[#0B0B0D] text-[#F5F2EB] shadow-[3px_3px_0_#D4FF00] transition hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[1px_1px_0_#D4FF00]"
          >
            <Menu className="h-4 w-4" />
          </button>
          <span className="hidden -rotate-1 bg-[#D4FF00] px-2.5 py-1 font-mono text-[10px] font-bold uppercase tracking-[0.16em] text-[#0B0B0D] sm:inline-block">
            RBI // INDIA 2015–2026
          </span>
        </div>

        <div className="flex items-center gap-3">
          <span className="mono-label hidden border border-white/25 bg-[#0B0B0D]/80 px-3 py-1.5 text-[10px] tabular-nums text-[#F5F2EB] sm:inline-block">
            N = {activeMonths}M
          </span>
          <button
            type="button"
            onClick={onOpenMethodology}
            className="mono-label border-2 border-[#F5F2EB] bg-[#0B0B0D] px-3.5 py-1.5 text-[10px] font-bold text-[#F5F2EB] shadow-[3px_3px_0_#FF2E4C] transition hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-[1px_1px_0_#FF2E4C]"
          >
            METHODOLOGY
          </button>
        </div>
      </header>

      {/* Asymmetric Stencil Hero Composition */}
      <motion.section
        exit={{ y: -36, opacity: 0, filter: "blur(6px)" }}
        transition={{ duration: 0.52, ease: [0.22, 1, 0.36, 1] }}
        className="relative z-10 mx-auto flex w-full max-w-6xl flex-col items-start px-6 md:px-14"
      >
        {/* Subtle dark radial backdrop behind type */}
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -inset-x-10 -inset-y-10 -z-10"
          style={{
            background:
              "radial-gradient(ellipse at 32% 48%, rgba(11,11,13,0.82) 0%, rgba(11,11,13,0.35) 58%, rgba(11,11,13,0) 80%)",
          }}
        />

        <motion.div
          initial={{ opacity: 0, x: -16 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
          className="mb-4 inline-flex items-center gap-2.5"
        >
          <span className="inline-block h-2.5 w-2.5 rotate-45 bg-[#D4FF00]" />
          <span className="font-mono text-[0.72rem] font-semibold uppercase tracking-[0.22em] text-[#D4FF00]">
            FLEXIBLE INFLATION TARGETING · 2%–6% STATUTORY BAND
          </span>
        </motion.div>

        {/* Monumental Geometric Headline with Chromatic Stencil Shadow */}
        <h1
          className="relative font-display font-extrabold uppercase tracking-[-0.035em] text-[#F5F2EB]"
          style={{ fontSize: "clamp(2.5rem, 6.2vw, 5.5rem)", lineHeight: 0.92 }}
        >
          <span className="block overflow-hidden">
            <motion.span
              className="block"
              style={{ textShadow: "4px 4px 0px #FF2E4C" }}
              initial={{ y: 52, opacity: 0 }}
              animate={{ y: 0, opacity: 1 }}
              transition={{ duration: 0.72, delay: 0.06, ease: [0.22, 1, 0.36, 1] }}
            >
              MONETARY
            </motion.span>
          </span>
          <span className="block overflow-hidden">
            <motion.span
              className="block text-transparent"
              style={{
                WebkitTextStroke: "2px #F5F2EB",
                textShadow: "4px 4px 0px rgba(0, 229, 255, 0.45)",
              }}
              initial={{ y: 52, opacity: 0 }}
              animate={{ y: 0, opacity: 1 }}
              transition={{ duration: 0.72, delay: 0.16, ease: [0.22, 1, 0.36, 1] }}
            >
              TRANSMISSION
            </motion.span>
          </span>
        </h1>

        <motion.p
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.26, ease: [0.22, 1, 0.36, 1] }}
          className="mt-5 max-w-xl border-l-2 border-[#00E5FF] pl-4 font-sans text-sm leading-relaxed text-[#D0D0D8] md:text-[15px]"
        >
          Empirical decomposition of RBI Policy Repo calibration, supply-driven
          food shocks, and Core CPI cooling across {m.months_total} monthly
          observations (2015–2026).
        </motion.p>

        {/* Brutalist Street-Art Primary CTA */}
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, delay: 0.36, ease: [0.22, 1, 0.36, 1] }}
          className="mt-7 flex flex-wrap items-center gap-6"
        >
          <button
            type="button"
            onClick={() => onEnterExplorer(0)}
            className="group relative overflow-hidden border-2 border-[#F5F2EB] bg-[#FF2E4C] px-7 py-3.5 font-mono text-[0.78rem] font-bold uppercase tracking-[0.2em] text-white shadow-[5px_5px_0_#D4FF00] transition-all duration-200 hover:translate-x-[2px] hover:translate-y-[2px] hover:shadow-[2px_2px_0_#D4FF00]"
          >
            <span
              aria-hidden="true"
              className="absolute inset-0 -translate-x-full bg-[#D4FF00] transition-transform duration-300 ease-out group-hover:translate-x-0"
            />
            <span className="relative z-10 inline-flex items-center gap-3 transition-colors duration-200 group-hover:text-[#0B0B0D]">
              ANALYZE TRANSMISSION
              <ArrowRight className="h-4 w-4 transition-transform duration-300 group-hover:translate-x-1" />
            </span>
          </button>

          <div className="flex items-center gap-3 select-none">
            <div className="relative h-6 w-px overflow-hidden bg-white/20">
              <motion.span
                className="absolute left-0 top-0 h-2.5 w-full bg-[#D4FF00]"
                animate={{ y: [-10, 24] }}
                transition={{ duration: 1.6, repeat: Infinity, ease: "easeInOut" }}
              />
            </div>
            <span className="font-mono text-[0.65rem] uppercase tracking-[0.2em] text-[#8F8F99]">
              SCROLL OR PRESS ENTER · CLICK CANVAS TO PULSE
            </span>
          </div>
        </motion.div>
      </motion.section>

      {/* Continuous Street-Poster Diagonal Slash Ticker (Replaces Bento Grid) */}
      <footer className="relative z-20 border-t-2 border-white/15 bg-[#0B0B0D]/85 px-6 py-3 backdrop-blur-md md:px-12">
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5 font-mono text-[11px] tabular-nums">
            {tickerItems.map((item, i) => (
              <React.Fragment key={item.label}>
                {i > 0 && (
                  <span aria-hidden="true" className="text-white/25">
                    //
                  </span>
                )}
                <button
                  type="button"
                  onClick={() => onEnterExplorer(item.chapter)}
                  className="group inline-flex items-center gap-2 py-0.5 text-left transition hover:opacity-100"
                >
                  <span className="text-[10px] tracking-[0.14em] text-[#8F8F99] group-hover:text-white">
                    {item.label}:
                  </span>
                  <span className={`font-bold tracking-wider ${item.color}`}>
                    {item.value}
                  </span>
                </button>
              </React.Fragment>
            ))}
          </div>

          <span className="mono-label hidden text-[10px] text-[#8F8F99] xl:inline">
            CLICK ANY METRIC TO JUMP TO MODULE
          </span>
        </div>
      </footer>
    </motion.div>
  );
};
