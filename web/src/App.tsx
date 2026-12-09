import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AnimatePresence,
  motion,
  useMotionValue,
  useSpring,
} from "framer-motion";
import { Menu } from "lucide-react";
import { CommandDrawer } from "./components/CommandDrawer";
import { HeroCover } from "./components/HeroCover";
import { MethodologyModal } from "./components/MethodologyModal";
import { TelemetryNode } from "./components/TelemetryNode";
import {
  DecompositionView,
  LocalProjectionsView,
  OverviewView,
  SvarPassThroughView,
  TransmissionLagView,
} from "./components/Visualizations";
import type {
  DateWindowId,
  MacroResultsPayload,
  ShockBps,
  ViewMeta,
} from "./types";

const VIEWS: ViewMeta[] = [
  {
    id: "overview",
    num: "01",
    label: "OVERVIEW",
    watermark: "REPO 6.00%",
    shortDesc: "Headline CPI swings against Policy Repo steps & 2%–6% FIT breaches.",
    keyMetric: "7.79% PEAK",
    takeaway:
      "Headline CPI breached the 6.0% statutory ceiling in 30 of 142 months, peaking at 7.79% in Apr 2022 before +250 bps of RBI rate hikes anchored inflation back into the tolerance band.",
  },
  {
    id: "decomposition",
    num: "02",
    label: "DECOMPOSITION",
    watermark: "CORE 3.07%",
    shortDesc: "Food supply shocks vs. Core demand pressure & ex-post Real Repo Rate.",
    keyMetric: "3.5× FOOD STD",
    takeaway:
      "Food & Beverages exhibit 3.5x the volatility of Core CPI (std 3.19% vs. 0.90%). Restrictive positive ex-post real policy rates cooled Core inflation from 7.09% back to 3.07%–4.62%.",
  },
  {
    id: "transmission",
    num: "03",
    label: "TRANSMISSION LAG",
    watermark: "LAG 14M",
    shortDesc: "0–24m cross-correlogram isolating the 3–6 quarter Core cooling channel.",
    keyMetric: "r = −0.3016",
    takeaway:
      "High-frequency food shocks mask monetary traction in Headline CPI, whereas Core CPI reveals a statistically significant cooling channel across lags 10–18m (peak r = −0.3016 at k = 14m).",
  },
  {
    id: "local-projections",
    num: "04",
    label: "JORDÀ LP (HAC)",
    watermark: "JORDÀ LP",
    shortDesc: "Direct LP impulse responses with 90%/95% Newey-West HAC ribbons & asymmetry.",
    keyMetric: "−0.49 PP H=18M",
    takeaway:
      "Controlling for lagged Core CPI, IIP growth, Brent crude, and USD/INR, a Policy Repo hike cools Core CPI significantly at h=14m and h=18m (p < 0.0001) under Newey-West HAC.",
  },
  {
    id: "svar-passthrough",
    num: "05",
    label: "SVAR & PASS-THROUGH",
    watermark: "SVAR-4",
    shortDesc: "4-variable Cholesky SVAR FEVD and two-stage WACR → G-Sec → Core CPI pass-through.",
    keyMetric: "12.27% FEVD",
    takeaway:
      "A Policy Repo shock transmits rapidly to overnight WACR (+95 bps per 100 bps at 1m) and 10Y G-Sec (+74 bps at 18m), while explaining 12.27% of Core CPI variance by h=24m.",
  },
];

export function App() {
  const [data, setData] = useState<MacroResultsPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showCover, setShowCover] = useState(true);
  const [activeIdx, setActiveIdx] = useState(0);
  const [panelOnly, setPanelOnly] = useState(false);
  const [dateWindow, setDateWindow] = useState<DateWindowId>("full");
  const [shockBps, setShockBps] = useState<ShockBps>(25);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [methodologyOpen, setMethodologyOpen] = useState(false);
  const [lockedHighlight, setLockedHighlight] = useState<string | null>(null);
  const [hoverHighlight, setHoverHighlight] = useState<string | null>(null);

  const lastWheelRef = useRef<number>(0);

  // Cursor parallax motion values for background watermark
  const rawX = useMotionValue(0);
  const rawY = useMotionValue(0);
  const parallaxX = useSpring(rawX, { stiffness: 90, damping: 24 });
  const parallaxY = useSpring(rawY, { stiffness: 90, damping: 24 });

  useEffect(() => {
    fetch(`${import.meta.env.BASE_URL}macro_results.json`)
      .then((res) => {
        if (!res.ok) throw new Error(`HTTP ${res.status}`);
        return res.json() as Promise<MacroResultsPayload>;
      })
      .then(setData)
      .catch((err: unknown) =>
        setError(
          err instanceof Error ? err.message : "Failed to load macro_results.json"
        )
      );
  }, []);

  // Reset per-view callout lock when switching chapters
  const selectChapter = useCallback((idx: number) => {
    setLockedHighlight(null);
    setHoverHighlight(null);
    setShowCover(false);
    setActiveIdx(idx);
  }, []);

  const enterExplorer = useCallback(
    (chapterIdx = 0) => {
      lastWheelRef.current = Date.now() + 50; // enforces >=750ms transition lock
      selectChapter(chapterIdx);
    },
    [selectChapter]
  );

  const returnToCover = useCallback(() => {
    lastWheelRef.current = Date.now() + 50;
    setLockedHighlight(null);
    setHoverHighlight(null);
    setShowCover(true);
  }, []);

  // Keyboard chapter & cover navigation
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (methodologyOpen || drawerOpen) return;
      if (showCover) {
        if (e.key === "Enter" || e.key === "ArrowDown" || e.key === " ") {
          e.preventDefault();
          enterExplorer(0);
        }
        return;
      }
      if (e.key === "ArrowRight" || e.key === "ArrowDown") {
        e.preventDefault();
        selectChapter((activeIdx + 1) % VIEWS.length);
      } else if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
        e.preventDefault();
        if (e.key === "ArrowUp" && activeIdx === 0) {
          returnToCover();
        } else {
          selectChapter((activeIdx - 1 + VIEWS.length) % VIEWS.length);
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [
    showCover,
    activeIdx,
    methodologyOpen,
    drawerOpen,
    selectChapter,
    enterExplorer,
    returnToCover,
  ]);

  // Debounced mouse-wheel / trackpad swipe navigation (750ms cooldown across cover & chapters)
  const handleWheel = useCallback(
    (e: React.WheelEvent<HTMLDivElement>) => {
      if (methodologyOpen || drawerOpen) return;
      const now = Date.now();
      if (now - lastWheelRef.current < 750) return;

      if (showCover) {
        if (e.deltaY > 25) {
          enterExplorer(0);
        }
        return;
      }

      if (Math.abs(e.deltaY) < 25) return;
      lastWheelRef.current = now;
      if (e.deltaY > 0) {
        selectChapter((activeIdx + 1) % VIEWS.length);
      } else if (activeIdx === 0) {
        returnToCover();
      } else {
        selectChapter(activeIdx - 1);
      }
    },
    [
      showCover,
      activeIdx,
      methodologyOpen,
      drawerOpen,
      selectChapter,
      enterExplorer,
      returnToCover,
    ]
  );

  const handleMouseMove = useCallback(
    (e: React.MouseEvent<HTMLDivElement>) => {
      const nx = (e.clientX / window.innerWidth - 0.5) * 2; // -1..1
      const ny = (e.clientY / window.innerHeight - 0.5) * 2;
      rawX.set(-nx * 14);
      rawY.set(-ny * 8);
    },
    [rawX, rawY]
  );

  const activeSeries = useMemo(() => {
    if (!data) return [];
    let s = panelOnly
      ? data.series.filter((pt) => pt.IIP_Growth_YoY !== null)
      : data.series;
    if (dateWindow === "pre-covid") {
      s = s.filter((pt) => pt.date <= "2019-12-31");
    } else if (dateWindow === "post-covid") {
      s = s.filter((pt) => pt.date >= "2020-01-31");
    }
    return s;
  }, [data, panelOnly, dateWindow]);

  const handleDownloadCsv = useCallback(() => {
    if (!activeSeries.length) return;
    const cols = [
      "date",
      "Headline_CPI_YoY",
      "Core_CPI_YoY",
      "Food_CPI_YoY",
      "Repo_Rate",
      "Real_Repo_Rate",
      "Core_Real_Repo_Rate",
      "WACR",
      "GSec_10Y",
      "IIP_Growth_YoY",
    ] as const;
    const header = cols.join(",");
    const rows = activeSeries.map((r) =>
      cols.map((c) => (r[c] === null ? "" : String(r[c]))).join(",")
    );
    const blob = new Blob([[header, ...rows].join("\n")], {
      type: "text/csv;charset=utf-8;",
    });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `rbi_macro_${dateWindow}_${activeSeries.length}m.csv`;
    a.click();
    URL.revokeObjectURL(url);
  }, [activeSeries, dateWindow]);

  const currentView = VIEWS[activeIdx];
  const activeHighlight = hoverHighlight ?? lockedHighlight;

  const toggleHighlight = (id: string) =>
    setLockedHighlight((prev) => (prev === id ? null : id));

  if (error) {
    return (
      <div className="telemetry-canvas flex min-h-screen items-center justify-center p-8 font-mono text-sm text-[#E63946]">
        TELEMETRY LOAD ERROR // {error}
      </div>
    );
  }

  if (!data) {
    return (
      <div className="telemetry-canvas flex min-h-screen items-center justify-center font-mono text-xs tracking-[0.2em] text-[#8A8A93]">
        LOADING RBI // FIT 2015–2026 TELEMETRY...
      </div>
    );
  }

  const m = data.metadata;
  const activeLast = activeSeries[activeSeries.length - 1] ?? data.series[data.series.length - 1];
  const activeBreachGt6 = activeSeries.filter((s) => s.Headline_CPI_YoY > 6.0).length;
  const activeBreachLt2 = activeSeries.filter((s) => s.Headline_CPI_YoY < 2.0).length;
  const activeCoreMean =
    activeSeries.length > 0
      ? activeSeries.reduce((acc, s) => acc + s.Core_CPI_YoY, 0) / activeSeries.length
      : m.core_mean;

  const peakPoint = activeSeries.reduce(
    (best, pt) => (pt.Headline_CPI_YoY > best.Headline_CPI_YoY ? pt : best),
    activeSeries[0] ?? data.series[0]
  );

  const overviewTakeaway = `Headline CPI breached the 6.0% statutory ceiling in ${activeBreachGt6} of ${activeSeries.length} months, peaking at ${peakPoint.Headline_CPI_YoY.toFixed(2)}% in ${peakPoint.label} across the ${dateWindow === "full" ? "2015–2026" : dateWindow === "pre-covid" ? "2015–2019" : "2020–2026"} window.`;

  const lpScale = shockBps / 25;
  const lp14 = data.lp_core.find((r) => r.horizon === 14);
  const lp18 = data.lp_core.find((r) => r.horizon === 18);

  const ptScale = shockBps / 100;
  const wacr1 = data.pass_through.find(
    (r) => r.target === "WACR" && r.horizon_months === 1
  );
  const gsec18 = data.pass_through.find(
    (r) => r.target === "GSec_10Y" && r.horizon_months === 18
  );
  const core18 = data.pass_through.find(
    (r) => r.target === "Core_CPI_YoY" && r.horizon_months === 18
  );

  const progressPct = ((activeIdx + 1) / VIEWS.length) * 100;

  return (
    <div
      onWheel={handleWheel}
      onMouseMove={handleMouseMove}
      className="min-h-screen bg-[#0B0B0D]"
    >
      <AnimatePresence mode="wait">
        {showCover ? (
          <HeroCover
            key="cover"
            data={data}
            activeMonths={activeSeries.length}
            onEnterExplorer={enterExplorer}
            onOpenDrawer={() => setDrawerOpen(true)}
            onOpenMethodology={() => setMethodologyOpen(true)}
          />
        ) : (
          <motion.div
            key="explorer"
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 18 }}
            transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
            className="street-canvas relative flex min-h-screen flex-col justify-between overflow-hidden px-5 py-4 md:px-10 md:py-6"
          >
            {/* Street-Art Bauhaus Left Color Edge Strip */}
            <div
              aria-hidden="true"
              className="pointer-events-none absolute left-0 top-0 z-20 hidden h-full w-2 flex-col md:flex"
            >
              <div className="h-[30%] w-full bg-[#FF2E4C]" />
              <div className="h-[18%] w-full bg-[#D4FF00]" />
              <div className="h-[22%] w-full bg-[#00E5FF]" />
              <div className="flex-1 bg-white/10" />
            </div>

            {/* Street-Poster Top Header */}
            <header className="relative z-20 flex items-center justify-between border-b-2 border-white/15 pb-3.5">
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={() => setDrawerOpen(true)}
                  aria-label="Open command drawer"
                  className="flex h-8 w-8 items-center justify-center border-2 border-[#F5F2EB] bg-[#0B0B0D] text-[#F5F2EB] shadow-[2px_2px_0_#D4FF00] transition hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-none"
                >
                  <Menu className="h-4 w-4" />
                </button>
                <span className="hidden -rotate-1 bg-[#D4FF00] px-2 py-0.5 font-mono text-[10px] font-bold uppercase tracking-[0.14em] text-[#0B0B0D] xl:inline-block">
                  MACRO-REGIME-ECONOMETRICS
                </span>
              </div>

              <button
                type="button"
                onClick={returnToCover}
                title="Return to Cover"
                className="font-display text-base font-extrabold tracking-[0.08em] text-[#F5F2EB] transition hover:opacity-80 sm:text-lg md:text-2xl"
              >
                RBI <span className="text-[#FF2E4C]">//</span> MONETARY TRANSMISSION
              </button>

              <div className="flex items-center gap-2.5">
                <button
                  type="button"
                  onClick={() => setPanelOnly((v) => !v)}
                  title="Toggle between full 142-month CPI/Repo sample and 135-month IIP macro panel"
                  className={`mono-label border-2 px-2.5 py-1 text-[10px] font-bold tabular-nums transition ${
                    panelOnly
                      ? "border-[#00E5FF] bg-[#00E5FF] text-[#0B0B0D]"
                      : "border-white/25 bg-[#0B0B0D] text-[#F5F2EB] hover:border-[#D4FF00] hover:text-[#D4FF00]"
                  }`}
                >
                  DATA: {activeSeries.length}M
                </button>
                <button
                  type="button"
                  onClick={() => setMethodologyOpen(true)}
                  className="mono-label border-2 border-[#F5F2EB] bg-[#0B0B0D] px-3 py-1 text-[10px] font-bold text-[#F5F2EB] shadow-[2px_2px_0_#FF2E4C] transition hover:translate-x-[1px] hover:translate-y-[1px] hover:shadow-none"
                >
                  METHODOLOGY
                </button>
              </div>
            </header>

      {/* Main Workspace */}
      <main className="relative z-10 my-auto grid flex-1 grid-cols-1 items-center gap-8 py-4 lg:grid-cols-[240px_1fr]">
        {/* Fixed Left Vertical Navigation Rail (Single Primary Chapter Selector) */}
        <aside className="hidden lg:flex lg:flex-col lg:justify-center lg:gap-5 lg:border-r lg:border-white/10 lg:pr-6">
          <div className="mono-label text-[10px] text-[#8A8A93]">
            TELEMETRY MODULES
          </div>
          <nav className="relative flex flex-col gap-3" aria-label="Primary modules">
            {VIEWS.map((v, idx) => {
              const active = idx === activeIdx;
              return (
                <button
                  key={v.id}
                  type="button"
                  onClick={() => selectChapter(idx)}
                  className={`group relative flex items-center gap-3 whitespace-nowrap py-0.5 text-left transition ${
                    active ? "text-white" : "text-[#8A8A93] hover:text-[#F4F4F6]"
                  }`}
                >
                  <span className="relative flex h-3 w-5 shrink-0 items-center">
                    {active ? (
                      <motion.span
                        layoutId="activeRailIndicator"
                        transition={{ type: "spring", stiffness: 360, damping: 32 }}
                        className="h-[3px] w-5 bg-[#D4FF00] shadow-[0_0_12px_rgba(212,255,0,0.85)]"
                      />
                    ) : (
                      <span className="h-[2px] w-2 bg-white/20 transition-all group-hover:w-3.5" />
                    )}
                  </span>
                  <span className="mono-label text-[11px] font-bold">
                    <span className={active ? "text-[#D4FF00]" : "text-[#8F8F99]"}>
                      {v.num}
                    </span>{" "}
                    {v.label}
                  </span>
                </button>
              );
            })}
          </nav>

          <div className="mt-5 space-y-0.5 border-t border-white/10 pt-4 font-mono text-[10px] tabular-nums leading-relaxed text-[#8A8A93]">
            <div>LATEST REPO: {activeLast.Repo_Rate.toFixed(2)}%</div>
            <div>LATEST CPI: {activeLast.Headline_CPI_YoY.toFixed(2)}%</div>
            <div>CORE MEAN: {activeCoreMean.toFixed(2)}%</div>
            {(dateWindow !== "full" || shockBps !== 25) && (
              <div className="pt-1 text-[#E63946]">
                {dateWindow !== "full" ? `WINDOW: ${dateWindow.toUpperCase()} ` : ""}
                {shockBps !== 25 ? `SHOCK: +${shockBps}BPS` : ""}
              </div>
            )}
          </div>
        </aside>

        {/* Central Data Canvas + Parallax Morphing Watermark + Anchored Reticles */}
        <section className="relative flex flex-col justify-center">
          {/* Giant Stroked Watermark with Cursor Parallax + Morph */}
          <motion.div
            aria-hidden="true"
            style={{ x: parallaxX, y: parallaxY }}
            className="pointer-events-none absolute inset-x-0 top-[56%] z-0 flex -translate-y-1/2 justify-center"
          >
            <AnimatePresence mode="wait">
              <motion.div
                key={currentView.watermark}
                initial={{ opacity: 0, scale: 0.96 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 1.02 }}
                transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
                className="watermark-outline"
              >
                {currentView.watermark}
              </motion.div>
            </AnimatePresence>
          </motion.div>

          {/* Dedicated Telemetry Reticle Header Strip (zero overlap with chart grid) */}
          <div className="relative z-10 mb-2 flex flex-wrap items-start justify-between gap-4 border-b border-white/10 pb-1">
            {currentView.id === "overview" && (
              <>
                <TelemetryNode
                  title="PEAK CPI BREACH"
                  value={`${peakPoint.Headline_CPI_YoY.toFixed(2)}%`}
                  detail={peakPoint.label}
                  accent="crimson"
                  active={lockedHighlight === "peak"}
                  onClick={() => toggleHighlight("peak")}
                  onMouseEnter={() => setHoverHighlight("peak")}
                  onMouseLeave={() => setHoverHighlight(null)}
                />
                <TelemetryNode
                  title="POLICY TIGHTENING"
                  value="+250 BPS"
                  detail="4.00% → 6.50%"
                  accent="white"
                  active={lockedHighlight === "tightening"}
                  onClick={() => toggleHighlight("tightening")}
                  onMouseEnter={() => setHoverHighlight("tightening")}
                  onMouseLeave={() => setHoverHighlight(null)}
                />
                <TelemetryNode
                  title="FIT BREACH MONTHS"
                  value={`${activeBreachGt6} >6%`}
                  detail={`${activeBreachLt2} <2% (${activeSeries.length}M)`}
                  accent="white"
                  active={lockedHighlight === "breaches"}
                  onClick={() => toggleHighlight("breaches")}
                  onMouseEnter={() => setHoverHighlight("breaches")}
                  onMouseLeave={() => setHoverHighlight(null)}
                />
              </>
            )}

            {currentView.id === "decomposition" && (
              <>
                <TelemetryNode
                  title="FOOD VOLATILITY"
                  value={`STD ${m.food_std.toFixed(2)}%`}
                  detail={`${m.food_min.toFixed(2)}% TO +${m.food_max.toFixed(2)}%`}
                  accent="crimson"
                  active={lockedHighlight === "food"}
                  onClick={() => toggleHighlight("food")}
                  onMouseEnter={() => setHoverHighlight("food")}
                  onMouseLeave={() => setHoverHighlight(null)}
                />
                <TelemetryNode
                  title="CORE VOLATILITY"
                  value={`STD ${m.core_std.toFixed(2)}%`}
                  detail="3.07% TO 7.09%"
                  accent="white"
                  active={lockedHighlight === "core"}
                  onClick={() => toggleHighlight("core")}
                  onMouseEnter={() => setHoverHighlight("core")}
                  onMouseLeave={() => setHoverHighlight(null)}
                />
                <TelemetryNode
                  title="EX-POST REAL RATE"
                  value={`+${m.real_rate_mean.toFixed(2)}% AVG`}
                  detail={`MIN ${m.real_rate_min.toFixed(2)}%`}
                  accent="white"
                  active={lockedHighlight === "real"}
                  onClick={() => toggleHighlight("real")}
                  onMouseEnter={() => setHoverHighlight("real")}
                  onMouseLeave={() => setHoverHighlight(null)}
                />
              </>
            )}

            {currentView.id === "transmission" && (
              <>
                <TelemetryNode
                  title="PEAK TRANSMISSION"
                  value={`${m.peak_ccf_r.toFixed(4)} r`}
                  detail={`LAG ${m.peak_ccf_lag}M (P=${m.peak_ccf_p.toFixed(4)})`}
                  accent="crimson"
                  active={lockedHighlight === "peak"}
                  onClick={() => toggleHighlight("peak")}
                  onMouseEnter={() => setHoverHighlight("peak")}
                  onMouseLeave={() => setHoverHighlight(null)}
                />
                <TelemetryNode
                  title="SIGNIFICANT WINDOW"
                  value="K = 10–18M"
                  detail="3–6 QUARTERS (RBI)"
                  accent="white"
                  active={lockedHighlight === "window"}
                  onClick={() => toggleHighlight("window")}
                  onMouseEnter={() => setHoverHighlight("window")}
                  onMouseLeave={() => setHoverHighlight(null)}
                />
              </>
            )}

            {currentView.id === "local-projections" && (
              <>
                <TelemetryNode
                  title={`LP CORE COOLING (H=18M · +${shockBps} BPS)`}
                  value={`${((lp18?.beta ?? -0.4875) * lpScale).toFixed(2)} PP`}
                  detail="P < 0.0001 (HAC)"
                  accent="crimson"
                  active={lockedHighlight === "h18"}
                  onClick={() => toggleHighlight("h18")}
                  onMouseEnter={() => setHoverHighlight("h18")}
                  onMouseLeave={() => setHoverHighlight(null)}
                />
                <TelemetryNode
                  title="AT 14 MONTHS (H=14M)"
                  value={`${((lp14?.beta ?? -0.3824) * lpScale).toFixed(2)} PP`}
                  detail={`P = ${lp14?.p_value.toFixed(4) ?? "0.0029"}`}
                  accent="white"
                  active={lockedHighlight === "h14"}
                  onClick={() => toggleHighlight("h14")}
                  onMouseEnter={() => setHoverHighlight("h14")}
                  onMouseLeave={() => setHoverHighlight(null)}
                />
              </>
            )}

            {currentView.id === "svar-passthrough" && (
              <>
                <TelemetryNode
                  title="SVAR(2) FEVD AT H=24M"
                  value={`${m.svar_fevd_repo_h24.toFixed(2)}%`}
                  detail="REPO VARIANCE SHARE"
                  accent="crimson"
                  active={lockedHighlight === "fevd"}
                  onClick={() => toggleHighlight("fevd")}
                  onMouseEnter={() => setHoverHighlight("fevd")}
                  onMouseLeave={() => setHoverHighlight(null)}
                />
                <TelemetryNode
                  title={`STAGE 1 WACR (+${shockBps} BPS)`}
                  value={`+${Math.round((wacr1?.pass_through_per_100bps ?? 0.95) * 100 * ptScale)} BPS`}
                  detail={`10Y G-SEC +${Math.round((gsec18?.pass_through_per_100bps ?? 0.74) * 100 * ptScale)} BPS`}
                  accent="white"
                  active={lockedHighlight === "stage1"}
                  onClick={() => toggleHighlight("stage1")}
                  onMouseEnter={() => setHoverHighlight("stage1")}
                  onMouseLeave={() => setHoverHighlight(null)}
                />
                <TelemetryNode
                  title="STAGE 2 CORE CPI (H=18M)"
                  value={`${((core18?.pass_through_per_100bps ?? -1.95) * ptScale).toFixed(2)} PP`}
                  detail={`PER +${shockBps} BPS SHOCK`}
                  accent="crimson"
                  active={lockedHighlight === "stage2"}
                  onClick={() => toggleHighlight("stage2")}
                  onMouseEnter={() => setHoverHighlight("stage2")}
                  onMouseLeave={() => setHoverHighlight(null)}
                />
              </>
            )}
          </div>

          {/* Animated Chapter Stage */}
          <div className="relative z-10 w-full pt-2">
            <AnimatePresence mode="wait">
              <motion.div
                key={currentView.id}
                initial={{ opacity: 0, y: 16, filter: "blur(4px)" }}
                animate={{ opacity: 1, y: 0, filter: "blur(0px)" }}
                exit={{ opacity: 0, y: -18, filter: "blur(4px)" }}
                transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
              >
                {currentView.id === "overview" && (
                  <OverviewView
                    series={activeSeries}
                    highlightId={activeHighlight}
                  />
                )}
                {currentView.id === "decomposition" && (
                  <DecompositionView
                    series={activeSeries}
                    highlightId={activeHighlight}
                  />
                )}
                {currentView.id === "transmission" && (
                  <TransmissionLagView
                    ccfCore={data.ccf_core}
                    ccfHeadline={data.ccf_headline}
                    ccfCorePrewhitened={data.ccf_core_prewhitened}
                    highlightId={activeHighlight}
                  />
                )}
                {currentView.id === "local-projections" && (
                  <LocalProjectionsView
                    lpCore={data.lp_core}
                    lpAsymmetric={data.lp_asymmetric}
                    shockBps={shockBps}
                    highlightId={activeHighlight}
                  />
                )}
                {currentView.id === "svar-passthrough" && (
                  <SvarPassThroughView
                    data={data}
                    shockBps={shockBps}
                    highlightId={activeHighlight}
                  />
                )}
              </motion.div>
            </AnimatePresence>
          </div>
        </section>
      </main>

      {/* Bottom Editorial Spec Strip (Minimal Progress Hairline replacing arrow stepper) */}
      <footer className="relative z-20 grid grid-cols-1 items-center gap-4 border-t border-white/10 pt-3.5 md:grid-cols-[290px_1fr_140px]">
        <div className="mono-label flex items-center gap-3 whitespace-nowrap text-[10px] text-[#8A8A93]">
          <a
            href="https://github.com/FlameS1122/macro-regime-econometrics"
            target="_blank"
            rel="noreferrer"
            className="transition hover:text-white"
          >
            GITHUB
          </a>
          <span>·</span>
          <a
            href="https://data.rbi.org.in"
            target="_blank"
            rel="noreferrer"
            className="transition hover:text-white"
          >
            RBI DBIE
          </a>
          <span>·</span>
          <a
            href="https://esankhyiki.mospi.gov.in"
            target="_blank"
            rel="noreferrer"
            className="transition hover:text-white"
          >
            MOSPI ESANKHYIKI
          </a>
        </div>

        <p className="text-center font-sans text-xs leading-relaxed text-[#8A8A93] md:px-4">
          {currentView.id === "overview" ? overviewTakeaway : currentView.takeaway}
        </p>

        {/* Quiet, non-clickable minimal progress hairline + SCROLL / ↑ ↓ hint */}
        <div
          aria-hidden="true"
          className="flex flex-col items-end gap-1.5 select-none"
        >
          <div className="h-[2px] w-28 overflow-hidden bg-white/15">
            <motion.div
              className="h-full bg-[#D4FF00]"
              initial={false}
              animate={{ width: `${progressPct}%` }}
              transition={{ type: "spring", stiffness: 260, damping: 28 }}
            />
          </div>
          <span className="font-mono text-[0.65rem] uppercase tracking-[0.18em] text-[#8F8F99]">
            SCROLL / ↑ ↓
          </span>
        </div>
      </footer>
          </motion.div>
        )}
      </AnimatePresence>

      <CommandDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        views={VIEWS}
        activeIdx={activeIdx}
        showingCover={showCover}
        onShowCover={returnToCover}
        onSelectView={selectChapter}
        dateWindow={dateWindow}
        onChangeDateWindow={setDateWindow}
        shockBps={shockBps}
        onChangeShockBps={setShockBps}
        onOpenMethodology={() => setMethodologyOpen(true)}
        onDownloadCsv={handleDownloadCsv}
      />

      <MethodologyModal
        open={methodologyOpen}
        onClose={() => setMethodologyOpen(false)}
        stationarity={data.stationarity}
        taylorRule={data.taylor_rule}
      />
    </div>
  );
}

export default App;
