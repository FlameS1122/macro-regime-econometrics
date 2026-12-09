import React, { useEffect, useMemo, useState } from "react";
import { motion } from "framer-motion";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ComposedChart,
  Line,
  LineChart,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import type {
  AsymLpPoint,
  CcfPoint,
  LpPoint,
  MacroResultsPayload,
  MacroSeriesPoint,
  PassThroughPoint,
  ShockBps,
} from "../types";

const C = {
  crimson: "#FF2E4C",
  volt: "#D4FF00",
  cyan: "#00E5FF",
  chalk: "#F5F2EB",
  muted: "#8F8F99",
  grid: "rgba(255, 255, 255, 0.065)",
};

const AXIS_TICK = {
  fill: C.muted,
  fontSize: 10,
  fontFamily: "JetBrains Mono, monospace",
};

const CURSOR_STYLE = {
  stroke: C.volt,
  strokeWidth: 1.2,
  strokeDasharray: "3 3",
};

function findNearestRange(
  data: MacroSeriesPoint[],
  startIso: string,
  endIso: string
): { x1: string; x2: string } | null {
  const slice = data.filter((d) => d.date >= startIso && d.date <= endIso);
  return slice.length ? { x1: slice[0].label, x2: slice[slice.length - 1].label } : null;
}

/* Shared brutalist tooltip shell */
const TooltipFrame: React.FC<{
  title: string;
  badge?: string;
  badgeCrimson?: boolean;
  children: React.ReactNode;
}> = ({ title, badge, badgeCrimson, children }) => (
  <div className="min-w-[225px] border-2 border-[#F5F2EB]/75 bg-[#0B0B0D]/95 px-3.5 py-2.5 font-mono text-[11px] tabular-nums shadow-[4px_4px_0_#FF2E4C] backdrop-blur-md">
    <div className="mb-1.5 flex items-center justify-between gap-3 border-b border-white/15 pb-1">
      <span className="font-bold tracking-widest text-white">{title}</span>
      {badge && (
        <span
          className={
            badgeCrimson
              ? "bg-[#FF2E4C] px-1.5 py-0.5 text-[9px] font-bold text-white"
              : "text-[#8F8F99]"
          }
        >
          {badge}
        </span>
      )}
    </div>
    <div className="space-y-1">{children}</div>
  </div>
);

const TooltipRow: React.FC<{ label: string; value: string; colorClass?: string }> = ({
  label,
  value,
  colorClass = "text-[#F5F2EB]",
}) => (
  <div className="flex justify-between gap-4">
    <span className="text-[#8F8F99]">{label}</span>
    <span className={`font-semibold ${colorClass}`}>{value}</span>
  </div>
);

function ModeTabs<T extends string>({
  options,
  value,
  onChange,
  activeTone = "crimson",
}: {
  options: ReadonlyArray<readonly [T, string]>;
  value: T;
  onChange: (v: T) => void;
  activeTone?: "crimson" | "volt";
}) {
  const activeCls =
    activeTone === "volt" ? "bg-[#D4FF00] text-[#0B0B0D]" : "bg-[#FF2E4C] text-white";
  return (
    <div className="inline-flex border-2 border-white/20 font-mono text-[10px] font-bold tracking-widest">
      {options.map(([id, label]) => (
        <button
          key={id}
          type="button"
          onClick={() => onChange(id)}
          className={`px-3 py-1.5 transition ${
            value === id ? activeCls : "bg-transparent text-[#8F8F99] hover:text-white"
          }`}
        >
          {label}
        </button>
      ))}
    </div>
  );
}

const MacroSeriesTooltip: React.FC<{
  active?: boolean;
  payload?: Array<{ payload: MacroSeriesPoint }>;
}> = ({ active, payload }) => {
  if (!active || !payload?.length) return null;
  const d = payload[0].payload;
  const hi = d.Headline_CPI_YoY > 6.0;
  const lo = d.Headline_CPI_YoY < 2.0;
  return (
    <TooltipFrame
      title={d.label}
      badge={hi ? "BREACH >6%" : lo ? "BREACH <2%" : `BASE ${d.CPI_Base_Year}`}
      badgeCrimson={hi || lo}
    >
      <TooltipRow label="REPO RATE" value={`${d.Repo_Rate.toFixed(2)}%`} colorClass="text-[#F5F2EB]" />
      <TooltipRow label="HEADLINE CPI" value={`${d.Headline_CPI_YoY.toFixed(2)}%`} colorClass="text-[#FF2E4C]" />
      <TooltipRow label="CORE CPI" value={`${d.Core_CPI_YoY.toFixed(2)}%`} colorClass="text-[#00E5FF]" />
      <TooltipRow label="FOOD CPI" value={`${d.Food_CPI_YoY.toFixed(2)}%`} colorClass="text-[#D4FF00]" />
      <div className="border-t border-white/15 pt-1">
        <TooltipRow
          label="REAL RATE"
          value={`${d.Real_Repo_Rate >= 0 ? "+" : ""}${d.Real_Repo_Rate.toFixed(2)} pp`}
          colorClass={d.Real_Repo_Rate >= 0 ? "text-[#00E5FF]" : "text-[#FF2E4C]"}
        />
      </div>
    </TooltipFrame>
  );
};

/* -------------------------------------------------------------------------- */
/* VIEW 01: OVERVIEW                                                          */
/* -------------------------------------------------------------------------- */
export const OverviewView: React.FC<{
  series: MacroSeriesPoint[];
  highlightId: string | null;
}> = ({ series, highlightId }) => {
  const [solo, setSolo] = useState<"headline" | "repo" | null>(null);
  const toggle = (k: "headline" | "repo") => setSolo((p) => (p === k ? null : k));

  const span = useMemo(() => {
    if (highlightId === "peak") return findNearestRange(series, "2022-03-31", "2022-09-30");
    if (highlightId === "tightening") return findNearestRange(series, "2022-05-01", "2023-02-28");
    return null;
  }, [series, highlightId]);

  const xInterval = Math.max(Math.floor(series.length / 10), 2);

  return (
    <div className="flex h-full w-full flex-col">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3 pt-1">
        <div className="flex flex-wrap items-center gap-4 font-mono text-[11px] tracking-widest">
          <button
            type="button"
            onClick={() => toggle("headline")}
            className={`inline-flex items-center gap-2 transition text-[#FF2E4C] ${
              solo && solo !== "headline" ? "opacity-35" : "opacity-100"
            }`}
          >
            <span className="h-[2px] w-4 bg-[#FF2E4C]" /> HEADLINE CPI YOY (%)
          </button>
          <button
            type="button"
            onClick={() => toggle("repo")}
            className={`inline-flex items-center gap-2 transition text-[#F5F2EB] ${
              solo && solo !== "repo" ? "opacity-35" : "opacity-100"
            }`}
          >
            <span className="h-[2px] w-4 bg-[#F5F2EB]" /> POLICY REPO RATE (%)
          </button>
          <span className="inline-flex items-center gap-2 text-[#8F8F99]">
            <span className="h-2.5 w-4 border border-dashed border-[#00E5FF]/50 bg-[#00E5FF]/[0.05]" />
            FIT 2–6% BAND
          </span>
        </div>
        <span className="mono-label text-[10px] tabular-nums text-[#8F8F99]">
          SAMPLE // {series.length} MONTHS ({series[0]?.label} – {series[series.length - 1]?.label})
        </span>
      </div>

      <div className="h-[325px] w-full md:h-[370px]">
        <ResponsiveContainer width="100%" height="100%" minWidth={260} minHeight={240}>
          <ComposedChart data={series} margin={{ top: 22, right: 16, left: -12, bottom: 4 }}>
            <CartesianGrid stroke={C.grid} vertical={false} />
            <XAxis dataKey="label" tick={AXIS_TICK} axisLine={{ stroke: "rgba(255,255,255,0.14)" }} tickLine={false} interval={xInterval} />
            <YAxis domain={[0, 9]} ticks={[0, 2, 4, 6, 8]} tick={AXIS_TICK} axisLine={false} tickLine={false} tickFormatter={(v: number) => `${v}%`} />
            <Tooltip content={<MacroSeriesTooltip />} cursor={CURSOR_STYLE} />
            <ReferenceArea y1={2} y2={6} fill="rgba(0, 229, 255, 0.04)" ifOverflow="extendDomain" />
            {span && <ReferenceArea x1={span.x1} x2={span.x2} fill="rgba(255, 46, 76, 0.16)" stroke={C.crimson} strokeDasharray="3 3" />}
            <ReferenceLine y={6} stroke={highlightId === "breaches" ? C.crimson : "rgba(0, 229, 255, 0.32)"} strokeDasharray="4 4" />
            <ReferenceLine y={4} stroke="rgba(255, 255, 255, 0.14)" strokeDasharray="2 6" />
            <ReferenceLine y={2} stroke="rgba(0, 229, 255, 0.32)" strokeDasharray="4 4" />
            <Line type="monotone" dataKey="Headline_CPI_YoY" stroke={C.crimson} strokeOpacity={solo && solo !== "headline" ? 0.18 : 1} strokeWidth={solo === "headline" ? 2.8 : 2.3} dot={false} animationDuration={650} animationEasing="ease-out" activeDot={{ r: 4, fill: C.crimson, stroke: "#0B0B0D", strokeWidth: 2 }} />
            <Line type="stepAfter" dataKey="Repo_Rate" stroke={C.chalk} strokeOpacity={solo && solo !== "repo" ? 0.18 : 1} strokeWidth={solo === "repo" ? 2.7 : 2.2} dot={false} animationDuration={650} animationEasing="ease-out" activeDot={{ r: 4, fill: C.chalk, stroke: "#0B0B0D", strokeWidth: 2 }} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* VIEW 02: DECOMPOSITION                                                     */
/* -------------------------------------------------------------------------- */
export const DecompositionView: React.FC<{
  series: MacroSeriesPoint[];
  highlightId: string | null;
}> = ({ series, highlightId }) => {
  const [solo, setSolo] = useState<"food" | "headline" | "core" | null>(null);
  const toggle = (k: "food" | "headline" | "core") => setSolo((p) => (p === k ? null : k));

  const span = useMemo(() => {
    if (highlightId === "food") return findNearestRange(series, "2025-07-01", "2025-12-31");
    if (highlightId === "core") return findNearestRange(series, "2021-01-01", "2022-12-31");
    if (highlightId === "real") return findNearestRange(series, "2020-01-01", "2022-09-30");
    return null;
  }, [series, highlightId]);

  const xInterval = Math.max(Math.floor(series.length / 10), 2);

  return (
    <div className="flex h-full w-full flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
        <div className="flex flex-wrap items-center gap-5 font-mono text-[11px] tracking-widest">
          {(
            [
              ["food", "FOOD CPI (STD 3.19%)", "text-[#D4FF00]", "border-b border-dashed border-[#D4FF00]"],
              ["headline", "HEADLINE CPI", "text-[#FF2E4C]", "bg-[#FF2E4C]"],
              ["core", "CORE CPI (STD 0.90%)", "text-[#00E5FF]", "bg-[#00E5FF]"],
            ] as const
          ).map(([k, label, txt, sw]) => (
            <button
              key={k}
              type="button"
              onClick={() => toggle(k)}
              className={`inline-flex items-center gap-2 transition ${txt} ${solo && solo !== k ? "opacity-30" : "opacity-100"}`}
            >
              <span className={`h-[2px] w-4 ${sw}`} /> {label}
            </button>
          ))}
        </div>
        <span className="mono-label text-[10px] text-[#8F8F99]">
          CLICK LEGEND TO SOLO // SYNCED REAL RATE
        </span>
      </div>

      <div className="h-[195px] w-full">
        <ResponsiveContainer width="100%" height="100%" minWidth={260} minHeight={160}>
          <LineChart data={series} syncId="decomp" margin={{ top: 14, right: 16, left: -12, bottom: 0 }}>
            <CartesianGrid stroke={C.grid} vertical={false} />
            <XAxis dataKey="label" hide />
            <YAxis domain={[-5, 13]} ticks={[-4, 0, 2, 6, 10]} tick={AXIS_TICK} axisLine={false} tickLine={false} tickFormatter={(v: number) => `${v}%`} />
            <Tooltip content={<MacroSeriesTooltip />} cursor={CURSOR_STYLE} />
            <ReferenceArea y1={2} y2={6} fill="rgba(0, 229, 255, 0.04)" />
            {span && <ReferenceArea x1={span.x1} x2={span.x2} fill="rgba(255, 46, 76, 0.14)" stroke={C.crimson} strokeDasharray="3 3" />}
            <ReferenceLine y={0} stroke="rgba(255,255,255,0.16)" />
            <Line type="monotone" dataKey="Food_CPI_YoY" stroke={C.volt} strokeOpacity={solo && solo !== "food" ? 0.16 : 1} strokeWidth={1.5} strokeDasharray="3 3" dot={false} animationDuration={650} animationEasing="ease-out" />
            <Line type="monotone" dataKey="Headline_CPI_YoY" stroke={C.crimson} strokeOpacity={solo && solo !== "headline" ? 0.16 : 1} strokeWidth={1.9} dot={false} animationDuration={650} animationEasing="ease-out" />
            <Line type="monotone" dataKey="Core_CPI_YoY" stroke={C.cyan} strokeOpacity={solo && solo !== "core" ? 0.16 : 1} strokeWidth={2.25} dot={false} animationDuration={650} animationEasing="ease-out" />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <div className="border-t border-white/15 pt-2.5">
        <div className="mb-1 flex items-center justify-between font-mono text-[10px] tracking-widest text-[#8F8F99]">
          <span>EX-POST REAL POLICY REPO RATE (REPO − CPI YOY)</span>
          <span className="text-[#00E5FF]">POSITIVE = RESTRICTIVE STANCE</span>
        </div>
        <div className="h-[135px] w-full">
          <ResponsiveContainer width="100%" height="100%" minWidth={260} minHeight={110}>
            <ComposedChart data={series} syncId="decomp" margin={{ top: 6, right: 16, left: -12, bottom: 4 }}>
              <CartesianGrid stroke={C.grid} vertical={false} />
              <XAxis dataKey="label" tick={AXIS_TICK} axisLine={{ stroke: "rgba(255,255,255,0.14)" }} tickLine={false} interval={xInterval} />
              <YAxis domain={[-5, 5]} ticks={[-4, 0, 4]} tick={AXIS_TICK} axisLine={false} tickLine={false} tickFormatter={(v: number) => `${v}pp`} />
              <Tooltip content={<MacroSeriesTooltip />} cursor={CURSOR_STYLE} />
              {span && <ReferenceArea x1={span.x1} x2={span.x2} fill="rgba(255, 46, 76, 0.12)" />}
              <ReferenceLine y={0} stroke="rgba(255,255,255,0.35)" />
              <Area type="monotone" dataKey="Real_Repo_Rate" stroke={C.cyan} fill="rgba(0, 229, 255, 0.14)" strokeWidth={1.8} dot={false} animationDuration={650} animationEasing="ease-out" />
              <Line type="monotone" dataKey="Core_Real_Repo_Rate" stroke={C.chalk} strokeDasharray="4 4" strokeWidth={1.4} dot={false} animationDuration={650} animationEasing="ease-out" />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* VIEW 03: TRANSMISSION LAG (0–24M CCF)                                      */
/* -------------------------------------------------------------------------- */
export const TransmissionLagView: React.FC<{
  ccfCore: CcfPoint[];
  ccfHeadline: CcfPoint[];
  ccfCorePrewhitened: CcfPoint[];
  highlightId: string | null;
}> = ({ ccfCore, ccfHeadline, ccfCorePrewhitened, highlightId }) => {
  const [mode, setMode] = useState<"core" | "headline" | "pw">("core");
  const activeData = mode === "core" ? ccfCore : mode === "headline" ? ccfHeadline : ccfCorePrewhitened;
  const ci = activeData[0]?.ci_95 ?? 0.173;

  return (
    <div className="flex h-full w-full flex-col">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3 pt-1">
        <ModeTabs
          activeTone="volt"
          value={mode}
          onChange={setMode}
          options={[
            ["core", "CORE CPI (ΔCORE)"],
            ["pw", "PRE-WHITENED CORE"],
            ["headline", "HEADLINE CPI (NOISY)"],
          ]}
        />
        <span className="mono-label text-[10px] text-[#8F8F99]">
          PEARSON r(&Delta;REPO<sub>t</sub>, &Delta;CPI<sub>t+k</sub>) &middot; &plusmn;1.96/&radic;N BOUNDS
        </span>
      </div>

      <div className="h-[325px] w-full md:h-[365px]">
        <ResponsiveContainer width="100%" height="100%" minWidth={260} minHeight={240}>
          <BarChart data={activeData} margin={{ top: 20, right: 16, left: -12, bottom: 14 }}>
            <CartesianGrid stroke={C.grid} vertical={false} />
            <XAxis dataKey="lag_months" tick={AXIS_TICK} axisLine={{ stroke: "rgba(255,255,255,0.14)" }} tickLine={false} tickFormatter={(v: number) => `${v}M`} />
            <YAxis domain={[-0.4, 0.35]} ticks={[-0.3, -0.15, 0, 0.15, 0.3]} tick={AXIS_TICK} axisLine={false} tickLine={false} tickFormatter={(v: number) => v.toFixed(2)} />
            <Tooltip
              cursor={{ fill: "rgba(255,255,255,0.04)" }}
              content={({ active, payload }) => {
                if (!active || !payload?.length) return null;
                const r = payload[0].payload as CcfPoint;
                return (
                  <TooltipFrame title={`LAG K = ${r.lag_months}M`} badge={r.significant ? "SIG 95%" : undefined} badgeCrimson={r.significant}>
                    <TooltipRow label="PEARSON r" value={r.pearson_r?.toFixed(4) ?? "—"} colorClass={r.significant ? "text-[#FF2E4C]" : "text-white"} />
                    <TooltipRow label="P-VALUE" value={r.p_value?.toFixed(4) ?? "—"} />
                    <TooltipRow label="95% BOUND" value={`±${r.ci_95.toFixed(4)}`} colorClass="text-[#8F8F99]" />
                  </TooltipFrame>
                );
              }}
            />
            {highlightId === "window" && <ReferenceArea x1={10} x2={18} fill="rgba(255, 46, 76, 0.13)" stroke={C.crimson} strokeDasharray="3 3" />}
            <ReferenceLine y={0} stroke="rgba(255,255,255,0.3)" />
            <ReferenceLine y={ci} stroke={C.cyan} strokeOpacity={0.45} strokeDasharray="4 4" />
            <ReferenceLine y={-ci} stroke={C.cyan} strokeOpacity={0.45} strokeDasharray="4 4" />
            <Bar dataKey="pearson_r" maxBarSize={20} animationDuration={850} animationEasing="ease-out">
              {activeData.map((e) => (
                <Cell
                  key={`lag-${e.lag_months}`}
                  fill={highlightId === "peak" && e.lag_months === 14 ? C.volt : e.significant ? C.crimson : "rgba(255, 255, 255, 0.22)"}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* CUSTOM SVG CONFIDENCE RIBBON CHART (ANIMATED PATH + BANDS)                 */
/* -------------------------------------------------------------------------- */
const ConfidenceRibbonSvg: React.FC<{
  animKey: string;
  horizons: number[];
  point: number[];
  outerLo: number[];
  outerHi: number[];
  innerLo?: number[];
  innerHi?: number[];
  secondaryPoint?: number[];
  secondaryLabel?: string;
  primaryLabel: string;
  yDomain: [number, number];
  yTicks: number[];
  pValues?: number[];
  nObs?: number[];
  highlightHorizon?: number;
  showPrimary?: boolean;
  showSecondary?: boolean;
}> = ({
  animKey,
  horizons,
  point,
  outerLo,
  outerHi,
  innerLo,
  innerHi,
  secondaryPoint,
  secondaryLabel,
  primaryLabel,
  yDomain,
  yTicks,
  pValues,
  nObs,
  highlightHorizon,
  showPrimary = true,
  showSecondary = true,
}) => {
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);
  useEffect(() => {
    setHoverIdx(null);
  }, [animKey]);

  const W = 820;
  const H = 340;
  const pad = { top: 24, right: 24, bottom: 36, left: 54 };
  const plotW = W - pad.left - pad.right;
  const plotH = H - pad.top - pad.bottom;

  const maxH = horizons[horizons.length - 1] || 24;
  const [yMin, yMax] = yDomain;
  const ySpan = yMax - yMin || 1;
  const sx = (h: number) => pad.left + (h / maxH) * plotW;
  const sy = (v: number) => pad.top + ((yMax - v) / ySpan) * plotH;

  const bandPolygon = (lo: number[], hi: number[]) => {
    const top = horizons.map((h, i) => `${sx(h).toFixed(1)},${sy(hi[i]).toFixed(1)}`);
    const bot = [...horizons]
      .reverse()
      .map((h, idx) => `${sx(h).toFixed(1)},${sy(lo[horizons.length - 1 - idx]).toFixed(1)}`);
    return [...top, ...bot].join(" ");
  };

  const linePath = (vals: number[]) =>
    vals.map((v, i) => `${i === 0 ? "M" : "L"}${sx(horizons[i]).toFixed(1)},${sy(v).toFixed(1)}`).join(" ");

  const activeIdx = hoverIdx;
  const pinIdx = highlightHorizon !== undefined ? horizons.indexOf(highlightHorizon) : -1;
  const clipId = `ribbon-clip-${animKey.replace(/[^a-zA-Z0-9_-]/g, "")}`;

  return (
    <div className="relative w-full select-none">
      <svg viewBox={`0 0 ${W} ${H}`} className="h-[320px] w-full overflow-visible md:h-[360px]" onMouseLeave={() => setHoverIdx(null)}>
        <defs>
          <clipPath id={clipId}>
            <motion.rect
              key={`clip-${animKey}`}
              x={pad.left - 8}
              y={0}
              height={H}
              initial={{ width: 0 }}
              animate={{ width: plotW + 16 }}
              transition={{ duration: 0.95, ease: "easeOut" }}
            />
          </clipPath>
        </defs>

        {yTicks.map((t) => (
          <g key={t}>
            <line x1={pad.left} x2={W - pad.right} y1={sy(t)} y2={sy(t)} stroke={t === 0 ? "rgba(255,255,255,0.36)" : C.grid} strokeDasharray={t === 0 ? undefined : "3 3"} />
            <text x={pad.left - 10} y={sy(t) + 3.5} textAnchor="end" fill={C.muted} fontSize="10" fontFamily="JetBrains Mono, monospace">
              {t.toFixed(2)}
            </text>
          </g>
        ))}

        {horizons.filter((h) => h % 3 === 0).map((h) => (
          <text key={h} x={sx(h)} y={H - 10} textAnchor="middle" fill={C.muted} fontSize="10" fontFamily="JetBrains Mono, monospace">
            {h}M
          </text>
        ))}

        {showPrimary && (
          <motion.g key={`bands-${animKey}`} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.65, delay: 0.15 }}>
            <polygon points={bandPolygon(outerLo, outerHi)} fill="rgba(255, 46, 76, 0.13)" />
            {innerLo && innerHi && <polygon points={bandPolygon(innerLo, innerHi)} fill="rgba(255, 46, 76, 0.25)" />}
          </motion.g>
        )}

        {secondaryPoint && showSecondary && (
          <path d={linePath(secondaryPoint)} clipPath={`url(#${clipId})`} fill="none" stroke={C.cyan} strokeWidth={2.1} strokeDasharray="5 4" />
        )}

        {showPrimary && (
          <path d={linePath(point)} clipPath={`url(#${clipId})`} fill="none" stroke={C.crimson} strokeWidth={2.6} />
        )}

        {pinIdx >= 0 && (
          <line x1={sx(horizons[pinIdx])} x2={sx(horizons[pinIdx])} y1={pad.top} y2={H - pad.bottom} stroke="rgba(212, 255, 0, 0.55)" strokeDasharray="3 3" />
        )}

        {showPrimary &&
          horizons.map((h, i) => {
            const isFocus = activeIdx === i || i === pinIdx;
            return <circle key={h} cx={sx(h)} cy={sy(point[i])} r={isFocus ? 4.8 : 2.5} fill={isFocus ? C.volt : C.crimson} stroke="#0B0B0D" strokeWidth={1.5} />;
          })}

        {activeIdx !== null && activeIdx >= 0 && (
          <line x1={sx(horizons[activeIdx])} x2={sx(horizons[activeIdx])} y1={pad.top} y2={H - pad.bottom} stroke={C.volt} strokeDasharray="3 3" pointerEvents="none" />
        )}

        {horizons.map((h, i) => {
          const sliceW = plotW / horizons.length;
          return <rect key={`hit-${h}`} x={sx(h) - sliceW / 2} y={pad.top} width={sliceW} height={plotH} fill="transparent" onMouseEnter={() => setHoverIdx(i)} />;
        })}
      </svg>

      {activeIdx !== null && activeIdx >= 0 && (
        <div className="pointer-events-none absolute right-4 top-3">
          <TooltipFrame title={`HORIZON H = ${horizons[activeIdx]}M`} badge={nObs ? `N=${nObs[activeIdx]}` : undefined}>
            <TooltipRow label={primaryLabel} value={`${point[activeIdx] >= 0 ? "+" : ""}${point[activeIdx].toFixed(4)} pp`} colorClass="text-[#FF2E4C]" />
            {secondaryPoint && secondaryLabel && (
              <TooltipRow label={secondaryLabel} value={`${secondaryPoint[activeIdx] >= 0 ? "+" : ""}${secondaryPoint[activeIdx].toFixed(4)} pp`} colorClass="text-[#00E5FF]" />
            )}
            <TooltipRow label="95% BAND" value={`[${outerLo[activeIdx].toFixed(2)}, ${outerHi[activeIdx].toFixed(2)}]`} />
            {pValues && (
              <TooltipRow
                label="P-VALUE"
                value={pValues[activeIdx] < 0.0001 ? "< 0.0001" : pValues[activeIdx].toFixed(4)}
                colorClass={pValues[activeIdx] < 0.05 ? "text-[#D4FF00]" : "text-[#8F8F99]"}
              />
            )}
          </TooltipFrame>
        </div>
      )}
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* VIEW 04: JORDÀ LOCAL PROJECTIONS (HAC)                                     */
/* -------------------------------------------------------------------------- */
export const LocalProjectionsView: React.FC<{
  lpCore: LpPoint[];
  lpAsymmetric: AsymLpPoint[];
  shockBps: ShockBps;
  highlightId: string | null;
}> = ({ lpCore, lpAsymmetric, shockBps, highlightId }) => {
  const [asymmetric, setAsymmetric] = useState(false);
  const [soloAsym, setSoloAsym] = useState<"hike" | "cut" | null>(null);

  const scale = shockBps / 25;
  const scaledLp = useMemo(
    () =>
      lpCore.map((d) => ({
        ...d,
        beta: d.beta * scale,
        ci90_lower: d.ci90_lower * scale,
        ci90_upper: d.ci90_upper * scale,
        ci95_lower: d.ci95_lower * scale,
        ci95_upper: d.ci95_upper * scale,
      })),
    [lpCore, scale]
  );

  const scaledAsym = useMemo(
    () =>
      lpAsymmetric.map((d) => ({
        ...d,
        irf_hike: d.irf_hike * scale,
        irf_cut_mag: d.irf_cut_mag * scale,
        ci90_hike_lower: d.ci90_hike_lower * scale,
        ci90_hike_upper: d.ci90_hike_upper * scale,
      })),
    [lpAsymmetric, scale]
  );

  const yDomain: [number, number] = shockBps === 25 ? [-0.75, 0.3] : shockBps === 50 ? [-1.5, 0.6] : [-3.0, 1.2];
  const yTicks = shockBps === 25 ? [-0.6, -0.4, -0.2, 0, 0.2] : shockBps === 50 ? [-1.2, -0.8, -0.4, 0, 0.4] : [-2.4, -1.6, -0.8, 0, 0.8];
  const asymDomain: [number, number] = shockBps === 25 ? [-1.0, 1.0] : shockBps === 50 ? [-2.0, 2.0] : [-4.0, 4.0];
  const asymTicks = shockBps === 25 ? [-0.8, -0.4, 0, 0.4, 0.8] : shockBps === 50 ? [-1.6, -0.8, 0, 0.8, 1.6] : [-3.2, -1.6, 0, 1.6, 3.2];
  const pinHorizon = highlightId === "h18" ? 18 : highlightId === "h14" ? 14 : undefined;

  return (
    <div className="flex h-full w-full flex-col">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3 pt-1">
        <ModeTabs
          activeTone={asymmetric ? "volt" : "crimson"}
          value={asymmetric ? "asym" : "base"}
          onChange={(v) => {
            setAsymmetric(v === "asym");
            if (v === "base") setSoloAsym(null);
          }}
          options={[
            ["base", `BASELINE (+${shockBps} BPS HIKE)`],
            ["asym", "ASYMMETRIC: HIKES VS. CUTS"],
          ]}
        />

        <div className="flex items-center gap-4 font-mono text-[10px] tracking-widest text-[#8F8F99]">
          {!asymmetric ? (
            <>
              <span className="inline-flex items-center gap-1.5 text-[#FF2E4C]">
                <span className="h-[2px] w-3.5 bg-[#FF2E4C]" /> β<sub>h</sub> RESPONSE
              </span>
              <span>90% &amp; 95% NEWEY-WEST HAC RIBBONS</span>
            </>
          ) : (
            <>
              <button type="button" onClick={() => setSoloAsym((p) => (p === "hike" ? null : "hike"))} className={`inline-flex items-center gap-1.5 text-[#FF2E4C] transition ${soloAsym === "cut" ? "opacity-30" : ""}`}>
                <span className="h-[2px] w-3.5 bg-[#FF2E4C]" /> RATE HIKES (+{shockBps} BPS)
              </button>
              <button type="button" onClick={() => setSoloAsym((p) => (p === "cut" ? null : "cut"))} className={`inline-flex items-center gap-1.5 text-[#00E5FF] transition ${soloAsym === "hike" ? "opacity-30" : ""}`}>
                <span className="h-[2px] w-3.5 border-b border-dashed border-[#00E5FF]" /> RATE CUTS (MAG.)
              </button>
            </>
          )}
        </div>
      </div>

      {!asymmetric ? (
        <ConfidenceRibbonSvg
          animKey={`lp-base-${shockBps}`}
          horizons={scaledLp.map((d) => d.horizon)}
          point={scaledLp.map((d) => d.beta)}
          outerLo={scaledLp.map((d) => d.ci95_lower)}
          outerHi={scaledLp.map((d) => d.ci95_upper)}
          innerLo={scaledLp.map((d) => d.ci90_lower)}
          innerHi={scaledLp.map((d) => d.ci90_upper)}
          primaryLabel="Δ CORE CPI"
          yDomain={yDomain}
          yTicks={yTicks}
          pValues={scaledLp.map((d) => d.p_value)}
          nObs={scaledLp.map((d) => d.n_obs)}
          highlightHorizon={pinHorizon}
        />
      ) : (
        <ConfidenceRibbonSvg
          animKey={`lp-asym-${shockBps}`}
          horizons={scaledAsym.map((d) => d.horizon)}
          point={scaledAsym.map((d) => d.irf_hike)}
          outerLo={scaledAsym.map((d) => d.ci90_hike_lower)}
          outerHi={scaledAsym.map((d) => d.ci90_hike_upper)}
          secondaryPoint={scaledAsym.map((d) => d.irf_cut_mag)}
          secondaryLabel="CUT MAG."
          primaryLabel="HIKE IRF"
          yDomain={asymDomain}
          yTicks={asymTicks}
          nObs={scaledAsym.map((d) => d.n_obs)}
          highlightHorizon={pinHorizon}
          showPrimary={soloAsym !== "cut"}
          showSecondary={soloAsym !== "hike"}
        />
      )}
    </div>
  );
};

/* -------------------------------------------------------------------------- */
/* VIEW 05: SVAR, FEVD & TWO-STAGE PASS-THROUGH                             */
/* -------------------------------------------------------------------------- */
export const SvarPassThroughView: React.FC<{
  data: MacroResultsPayload;
  shockBps: ShockBps;
  highlightId: string | null;
  lockedHighlightId?: string | null;
}> = ({ data, shockBps, highlightId, lockedHighlightId }) => {
  const [panel, setPanel] = useState<"passthrough" | "fevd" | "irf">("passthrough");
  const [soloPt, setSoloPt] = useState<"WACR" | "GSec_10Y" | "Core_CPI_YoY" | null>(null);
  const [soloFevd, setSoloFevd] = useState<string | null>(null);

  useEffect(() => {
    if (lockedHighlightId === "fevd") setPanel("fevd");
    else if (lockedHighlightId === "stage1" || lockedHighlightId === "stage2") setPanel("passthrough");
  }, [lockedHighlightId]);

  const ptScale = shockBps / 100;
  const irfScale = shockBps / 25;

  const ptRows = useMemo(() => {
    const byTarget = (t: PassThroughPoint["target"]) =>
      new Map(data.pass_through.filter((r) => r.target === t).map((r) => [r.horizon_months, r.pass_through_per_100bps * ptScale]));
    const wacr = byTarget("WACR");
    const gsec = byTarget("GSec_10Y");
    const core = byTarget("Core_CPI_YoY");
    return [0, 1, 3, 6, 12, 14, 18].map((h) => ({
      horizon: `${h}M`,
      WACR: wacr.get(h) ?? 0,
      GSec_10Y: gsec.get(h) ?? 0,
      Core_CPI_YoY: core.get(h) ?? 0,
    }));
  }, [data.pass_through, ptScale]);

  const scaledIrf = useMemo(
    () => data.svar_irf.map((d) => ({ ...d, irf: d.irf * irfScale, ci_lower: d.ci_lower * irfScale, ci_upper: d.ci_upper * irfScale })),
    [data.svar_irf, irfScale]
  );

  const irfDomain: [number, number] = shockBps === 25 ? [-0.3, 0.1] : shockBps === 50 ? [-0.6, 0.2] : [-1.2, 0.4];
  const irfTicks = shockBps === 25 ? [-0.25, -0.15, -0.05, 0, 0.05] : shockBps === 50 ? [-0.5, -0.3, -0.1, 0, 0.1] : [-1.0, -0.6, -0.2, 0, 0.2];
  const ptDomain: [number, number] = shockBps === 100 ? [-2.2, 1.8] : shockBps === 50 ? [-1.1, 0.9] : [-0.6, 0.5];
  const ptTicks = shockBps === 100 ? [-2, -1, 0, 1] : shockBps === 50 ? [-1.0, -0.5, 0, 0.5] : [-0.5, -0.25, 0, 0.25, 0.5];

  return (
    <div className="flex h-full w-full flex-col">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-3 pt-1">
        <ModeTabs
          value={panel}
          onChange={setPanel}
          options={[
            ["passthrough", `TWO-STAGE PASS-THROUGH (+${shockBps} BPS)`],
            ["fevd", "CORE CPI FEVD (%)"],
            ["irf", `SVAR(${data.metadata.svar_lags}) CHOLESKY IRF`],
          ]}
        />

        <div className="flex flex-wrap items-center gap-4 font-mono text-[10px] tracking-widest text-[#8F8F99]">
          {panel === "passthrough" &&
            (
              [
                ["WACR", "WACR", "text-[#F5F2EB]", "bg-[#F5F2EB]"],
                ["GSec_10Y", "10Y G-SEC", "text-[#00E5FF]", "bg-[#00E5FF]"],
                ["Core_CPI_YoY", "CORE CPI", "text-[#FF2E4C]", "bg-[#FF2E4C]"],
              ] as const
            ).map(([key, label, txt, bg]) => (
              <button key={key} type="button" onClick={() => setSoloPt((p) => (p === key ? null : key))} className={`inline-flex items-center gap-1.5 transition ${txt} ${soloPt && soloPt !== key ? "opacity-30" : ""}`}>
                <span className={`h-[2px] w-3.5 ${bg}`} /> {label}
              </button>
            ))}
          {panel === "fevd" &&
            (
              [
                ["Repo_Rate", "REPO", "text-[#FF2E4C]", "bg-[#FF2E4C]/85"],
                ["Brent_YoY", "BRENT", "text-[#D4FF00]", "bg-[#D4FF00]/65"],
                ["IIP_Growth_YoY", "IIP", "text-[#00E5FF]", "bg-[#00E5FF]/60"],
                ["Core_CPI_YoY", "CORE OWN", "text-[#F5F2EB]", "bg-white/25"],
              ] as const
            ).map(([key, label, txt, bg]) => (
              <button key={key} type="button" onClick={() => setSoloFevd((p) => (p === key ? null : key))} className={`inline-flex items-center gap-1.5 transition ${txt} ${soloFevd && soloFevd !== key ? "opacity-30" : ""}`}>
                <span className={`h-2.5 w-2.5 ${bg}`} /> {label}
              </button>
            ))}
          {panel === "irf" && <span>ORDERING: [IIP → CORE CPI → BRENT → REPO] · 95% BOOT CI</span>}
        </div>
      </div>

      {panel === "passthrough" && (
        <div className="h-[325px] w-full md:h-[365px]">
          <ResponsiveContainer width="100%" height="100%" minWidth={260} minHeight={240}>
            <LineChart data={ptRows} margin={{ top: 20, right: 16, left: -12, bottom: 10 }}>
              <CartesianGrid stroke={C.grid} vertical={false} />
              <XAxis dataKey="horizon" tick={AXIS_TICK} axisLine={{ stroke: "rgba(255,255,255,0.14)" }} tickLine={false} />
              <YAxis domain={ptDomain} ticks={ptTicks} tick={AXIS_TICK} axisLine={false} tickLine={false} tickFormatter={(v: number) => `${v}pp`} />
              <Tooltip
                cursor={CURSOR_STYLE}
                content={({ active, payload }) => {
                  if (!active || !payload?.length) return null;
                  const r = payload[0].payload as (typeof ptRows)[number];
                  return (
                    <TooltipFrame title={`+${shockBps} BPS · H = ${r.horizon}`}>
                      <TooltipRow label="STAGE 1 WACR" value={`${r.WACR >= 0 ? "+" : ""}${r.WACR.toFixed(2)} pp`} colorClass="text-[#F5F2EB]" />
                      <TooltipRow label="10Y G-SEC" value={`${r.GSec_10Y >= 0 ? "+" : ""}${r.GSec_10Y.toFixed(2)} pp`} colorClass="text-[#00E5FF]" />
                      <TooltipRow label="STAGE 2 CORE CPI" value={`${r.Core_CPI_YoY.toFixed(2)} pp`} colorClass="text-[#FF2E4C]" />
                    </TooltipFrame>
                  );
                }}
              />
              <ReferenceLine y={ptScale} stroke="rgba(255,255,255,0.28)" strokeDasharray="3 3" />
              <ReferenceLine y={0} stroke="rgba(255,255,255,0.24)" />
              <Line type="monotone" dataKey="WACR" stroke={C.chalk} strokeOpacity={soloPt && soloPt !== "WACR" ? 0.16 : 1} strokeWidth={2.3} dot={{ r: 3.5, fill: C.chalk }} animationDuration={650} animationEasing="ease-out" />
              <Line type="monotone" dataKey="GSec_10Y" stroke={C.cyan} strokeOpacity={soloPt && soloPt !== "GSec_10Y" ? 0.16 : 1} strokeWidth={2.0} dot={{ r: 3.5, fill: C.cyan }} animationDuration={650} animationEasing="ease-out" />
              <Line type="monotone" dataKey="Core_CPI_YoY" stroke={C.crimson} strokeOpacity={soloPt && soloPt !== "Core_CPI_YoY" ? 0.16 : 1} strokeWidth={2.4} dot={{ r: 3.5, fill: C.crimson }} animationDuration={650} animationEasing="ease-out" />
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}

      {panel === "fevd" && (
        <div className="h-[325px] w-full md:h-[365px]">
          <ResponsiveContainer width="100%" height="100%" minWidth={260} minHeight={240}>
            <AreaChart data={data.svar_fevd} margin={{ top: 20, right: 16, left: -12, bottom: 10 }}>
              <CartesianGrid stroke={C.grid} vertical={false} />
              <XAxis dataKey="horizon" tick={AXIS_TICK} axisLine={{ stroke: "rgba(255,255,255,0.14)" }} tickLine={false} tickFormatter={(v: number) => `${v}M`} />
              <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} tick={AXIS_TICK} axisLine={false} tickLine={false} tickFormatter={(v: number) => `${v}%`} />
              <Tooltip
                cursor={CURSOR_STYLE}
                content={({ active, payload }) => {
                  if (!active || !payload?.length) return null;
                  const r = payload[0].payload;
                  return (
                    <TooltipFrame title={`CORE CPI FEVD · H = ${r.horizon}M`}>
                      <TooltipRow label="POLICY REPO" value={`${r.Repo_Rate.toFixed(2)}%`} colorClass="text-[#FF2E4C]" />
                      <TooltipRow label="BRENT CRUDE" value={`${r.Brent_YoY.toFixed(2)}%`} colorClass="text-[#D4FF00]" />
                      <TooltipRow label="IIP GROWTH" value={`${r.IIP_Growth_YoY.toFixed(2)}%`} colorClass="text-[#00E5FF]" />
                      <TooltipRow label="CORE OWN" value={`${r.Core_CPI_YoY.toFixed(2)}%`} colorClass="text-[#F5F2EB]" />
                    </TooltipFrame>
                  );
                }}
              />
              <Area type="monotone" dataKey="Core_CPI_YoY" stackId="1" stroke="rgba(255,255,255,0.35)" fill="rgba(255,255,255,0.12)" fillOpacity={soloFevd && soloFevd !== "Core_CPI_YoY" ? 0.15 : 1} animationDuration={650} />
              <Area type="monotone" dataKey="IIP_Growth_YoY" stackId="1" stroke={C.cyan} fill="rgba(0,229,255,0.28)" fillOpacity={soloFevd && soloFevd !== "IIP_Growth_YoY" ? 0.15 : 1} animationDuration={650} />
              <Area type="monotone" dataKey="Brent_YoY" stackId="1" stroke={C.volt} fill="rgba(212,255,0,0.30)" fillOpacity={soloFevd && soloFevd !== "Brent_YoY" ? 0.15 : 1} animationDuration={650} />
              <Area type="monotone" dataKey="Repo_Rate" stackId="1" stroke={C.crimson} fill="rgba(255,46,76,0.72)" fillOpacity={soloFevd && soloFevd !== "Repo_Rate" ? 0.15 : 1} animationDuration={650} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}

      {panel === "irf" && (
        <ConfidenceRibbonSvg
          animKey={`svar-irf-${shockBps}`}
          horizons={scaledIrf.map((d) => d.horizon)}
          point={scaledIrf.map((d) => d.irf)}
          outerLo={scaledIrf.map((d) => d.ci_lower)}
          outerHi={scaledIrf.map((d) => d.ci_upper)}
          primaryLabel="SVAR IRF"
          yDomain={irfDomain}
          yTicks={irfTicks}
          highlightHorizon={highlightId === "fevd" ? 24 : 18}
        />
      )}
    </div>
  );
};
