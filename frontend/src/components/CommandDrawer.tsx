import React, { useEffect } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { BookOpen, Download, ExternalLink, FileSpreadsheet, X } from "lucide-react";
import type { DateWindowId, ShockBps, ViewMeta } from "../types";

interface CommandDrawerProps {
  open: boolean;
  onClose: () => void;
  views: ViewMeta[];
  activeIdx: number;
  showingCover: boolean;
  onShowCover: () => void;
  onSelectView: (idx: number) => void;
  dateWindow: DateWindowId;
  onChangeDateWindow: (w: DateWindowId) => void;
  shockBps: ShockBps;
  onChangeShockBps: (s: ShockBps) => void;
  onOpenMethodology: () => void;
  onDownloadCsv: () => void;
}

const DATE_WINDOWS: Array<{ id: DateWindowId; label: string; span: string }> = [
  { id: "full", label: "FULL SAMPLE", span: "2015–2026" },
  { id: "pre-covid", label: "PRE-COVID", span: "2015–2019" },
  { id: "post-covid", label: "POST-COVID TIGHTENING", span: "2020–2026" },
];

const SHOCK_OPTIONS: ShockBps[] = [25, 50, 100];

export const CommandDrawer: React.FC<CommandDrawerProps> = ({
  open,
  onClose,
  views,
  activeIdx,
  showingCover,
  onShowCover,
  onSelectView,
  dateWindow,
  onChangeDateWindow,
  shockBps,
  onChangeShockBps,
  onOpenMethodology,
  onDownloadCsv,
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
        <div className="fixed inset-0 z-50 flex">
          {/* Backdrop */}
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.25 }}
            onClick={onClose}
            aria-hidden="true"
            className="fixed inset-0 bg-black/65 backdrop-blur-sm"
          />

          {/* Full-Height Slide-Over Command Drawer (Street-Art Geometric) */}
          <motion.aside
            role="dialog"
            aria-modal="true"
            aria-label="Command Drawer"
            initial={{ x: "-100%" }}
            animate={{ x: 0 }}
            exit={{ x: "-100%" }}
            transition={{ type: "spring", stiffness: 280, damping: 30 }}
            className="relative z-10 flex h-full w-full max-w-[400px] flex-col justify-between overflow-y-auto border-r-2 border-[#F5F2EB]/25 bg-[#0B0B0D]/95 p-6 backdrop-blur-xl"
          >
            <div>
              {/* Drawer Header */}
              <div className="flex items-center justify-between border-b-2 border-white/15 pb-4">
                <div>
                  <div className="inline-block bg-[#D4FF00] px-2 py-0.5 font-mono text-[10px] font-bold uppercase tracking-[0.15em] text-[#0B0B0D]">
                    COMMAND DRAWER // TELEMETRY
                  </div>
                  <div className="mt-1.5 font-display text-lg font-extrabold tracking-wider text-white">
                    RBI // MONETARY TRANSMISSION
                  </div>
                </div>
                <button
                  type="button"
                  onClick={onClose}
                  aria-label="Close command drawer"
                  className="flex h-8 w-8 items-center justify-center border-2 border-[#F5F2EB]/40 text-[#F5F2EB] transition hover:border-[#FF2E4C] hover:text-[#FF2E4C]"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              {/* 1. Chapter Index */}
              <div className="mt-6">
                <div className="mono-label mb-3 text-[10px] text-[#8F8F99]">
                  01 // CHAPTER INDEX
                </div>
                <div className="space-y-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      onShowCover();
                      onClose();
                    }}
                    className={`w-full border-2 px-3 py-2 text-left transition ${
                      showingCover
                        ? "border-[#D4FF00] bg-[#D4FF00]/15 shadow-[3px_3px_0_#D4FF00]"
                        : "border-white/10 bg-white/[0.02] hover:border-white/35"
                    }`}
                  >
                    <div className="flex items-center justify-between font-mono text-[11px] tracking-widest">
                      <span className={showingCover ? "font-bold text-white" : "text-[#F5F2EB]"}>
                        <span className="text-[#D4FF00]">00</span> COVER
                      </span>
                      <span className="text-[10px] tabular-nums text-[#8F8F99]">
                        3D MURAL
                      </span>
                    </div>
                  </button>
                  {views.map((v, idx) => {
                    const active = !showingCover && idx === activeIdx;
                    return (
                      <button
                        key={v.id}
                        type="button"
                        onClick={() => {
                          onSelectView(idx);
                          onClose();
                        }}
                        className={`w-full border-2 px-3 py-2.5 text-left transition ${
                          active
                            ? "border-[#FF2E4C] bg-[#FF2E4C]/12 shadow-[3px_3px_0_#FF2E4C]"
                            : "border-white/10 bg-white/[0.02] hover:border-white/35"
                        }`}
                      >
                        <div className="flex items-center justify-between font-mono text-[11px] tracking-widest">
                          <span className={active ? "font-bold text-white" : "text-[#F5F2EB]"}>
                            <span className="text-[#FF2E4C]">{v.num}</span> {v.label}
                          </span>
                          <span className="text-[10px] tabular-nums text-[#8F8F99]">
                            {v.keyMetric}
                          </span>
                        </div>
                        <p className="mt-1 text-[11px] leading-snug text-[#8F8F99]">
                          {v.shortDesc}
                        </p>
                      </button>
                    );
                  })}
                </div>
              </div>

              {/* 2. Interactive Controls */}
              <div className="mt-6 border-t border-white/10 pt-5">
                <div className="mono-label mb-3 text-[10px] text-[#8F8F99]">
                  02 // INTERACTIVE TELEMETRY CONTROLS
                </div>

                {/* Date Window Filter */}
                <div className="mb-4">
                  <div className="mono-label mb-2 text-[10px] text-[#F5F2EB]/80">
                    DATE WINDOW (VIEWS 01–02)
                  </div>
                  <div className="grid grid-cols-1 gap-1.5">
                    {DATE_WINDOWS.map((w) => {
                      const active = dateWindow === w.id;
                      return (
                        <button
                          key={w.id}
                          type="button"
                          onClick={() => onChangeDateWindow(w.id)}
                          className={`flex items-center justify-between border-2 px-3 py-2 font-mono text-[10px] tracking-widest transition ${
                            active
                              ? "border-[#00E5FF] bg-[#00E5FF]/15 font-bold text-white"
                              : "border-white/10 text-[#8F8F99] hover:border-white/35 hover:text-white"
                          }`}
                        >
                          <span>{w.label}</span>
                          <span className="tabular-nums text-[#8F8F99]">{w.span}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Shock Magnitude Toggle */}
                <div>
                  <div className="mono-label mb-2 text-[10px] text-[#F5F2EB]/80">
                    SHOCK MAGNITUDE (VIEWS 04–05)
                  </div>
                  <div className="grid grid-cols-3 gap-1.5">
                    {SHOCK_OPTIONS.map((bps) => {
                      const active = shockBps === bps;
                      return (
                        <button
                          key={bps}
                          type="button"
                          onClick={() => onChangeShockBps(bps)}
                          className={`border-2 py-2 font-mono text-[11px] font-bold tabular-nums tracking-wider transition ${
                            active
                              ? "border-[#D4FF00] bg-[#D4FF00] text-[#0B0B0D]"
                              : "border-white/15 text-[#8F8F99] hover:border-white/40 hover:text-white"
                          }`}
                        >
                          +{bps} BPS
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>
            </div>

            {/* 3. Quick Links */}
            <div className="mt-6 border-t border-white/10 pt-5">
              <div className="mono-label mb-3 text-[10px] text-[#8F8F99]">
                03 // QUICK LINKS &amp; EXPORTS
              </div>
              <div className="grid grid-cols-1 gap-2 font-mono text-[11px] tracking-widest">
                <button
                  type="button"
                  onClick={() => {
                    onClose();
                    onOpenMethodology();
                  }}
                  className="flex items-center justify-between border border-white/15 px-3 py-2 text-[#F5F2EB] transition hover:border-[#FF2E4C] hover:text-[#FF2E4C]"
                >
                  <span className="inline-flex items-center gap-2">
                    <BookOpen className="h-3.5 w-3.5" /> METHODOLOGY EQUATIONS
                  </span>
                  <span className="text-[10px] text-[#8F8F99]">MODAL</span>
                </button>

                <button
                  type="button"
                  onClick={onDownloadCsv}
                  className="flex items-center justify-between border border-white/15 px-3 py-2 text-[#F5F2EB] transition hover:border-white/45"
                >
                  <span className="inline-flex items-center gap-2">
                    <FileSpreadsheet className="h-3.5 w-3.5" /> DOWNLOAD CSV SUMMARY
                  </span>
                  <span className="text-[10px] text-[#8F8F99]">.CSV</span>
                </button>

                <a
                  href={`${import.meta.env.BASE_URL}macro_results.json`}
                  download="macro_results.json"
                  className="flex items-center justify-between border border-white/15 px-3 py-2 text-[#F5F2EB] transition hover:border-white/45"
                >
                  <span className="inline-flex items-center gap-2">
                    <Download className="h-3.5 w-3.5" /> DOWNLOAD TELEMETRY JSON
                  </span>
                  <span className="text-[10px] text-[#8F8F99]">.JSON</span>
                </a>

                <a
                  href="https://github.com/FlameS1122/macro-regime-econometrics"
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center justify-between border border-white/10 px-3 py-2 text-[#8F8F99] transition hover:border-white/35 hover:text-white"
                >
                  <span className="inline-flex items-center gap-2">
                    <ExternalLink className="h-3.5 w-3.5" /> GITHUB REPOSITORY
                  </span>
                  <span className="text-[10px]">↗</span>
                </a>
              </div>
            </div>
          </motion.aside>
        </div>
      )}
    </AnimatePresence>
  );
};
