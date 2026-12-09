import React from "react";
import { motion } from "framer-motion";

interface TelemetryNodeProps {
  title: string;
  value: string;
  detail: string;
  accent?: "white" | "crimson";
  active?: boolean;
  onClick?: () => void;
  onMouseEnter?: () => void;
  onMouseLeave?: () => void;
  className?: string;
}

export const TelemetryNode: React.FC<TelemetryNodeProps> = ({
  title,
  value,
  detail,
  accent = "white",
  active = false,
  onClick,
  onMouseEnter,
  onMouseLeave,
  className = "",
}) => {
  const isCrimson = accent === "crimson" || active;
  const dotColor = isCrimson ? "bg-[#FF2E4C]" : "bg-[#D4FF00]";
  const ringBorder = isCrimson ? "border-[#FF2E4C]" : "border-[#F5F2EB]/75";
  const pulseBorder = isCrimson ? "border-[#FF2E4C]" : "border-[#D4FF00]";
  const valueColor = isCrimson ? "text-[#FF2E4C]" : "text-[#F5F2EB]";

  return (
    <button
      type="button"
      onClick={onClick}
      onMouseEnter={onMouseEnter}
      onMouseLeave={onMouseLeave}
      aria-pressed={active}
      className={`group relative flex flex-col items-start text-left transition focus:outline-none ${className}`}
    >
      <div className="inline-flex items-center gap-3">
        {/* Rotated geometric diamond/square stencil target with radar pulse */}
        <span
          aria-hidden="true"
          className={`relative flex h-6 w-6 shrink-0 rotate-45 items-center justify-center border-2 ${ringBorder} transition-transform duration-300 group-hover:scale-110`}
        >
          <motion.span
            className={`pointer-events-none absolute inset-0 border ${pulseBorder}`}
            initial={{ scale: 1, opacity: 0.5 }}
            animate={{ scale: [1, 1.65], opacity: [0.5, 0] }}
            transition={{
              duration: 2.6,
              repeat: Infinity,
              ease: "easeOut",
            }}
          />
          <span className={`h-1.5 w-1.5 ${dotColor}`} />
        </span>

        <div className="min-w-0 leading-tight">
          <div className="mono-label flex items-center gap-2 text-[10px] text-[#8F8F99] transition group-hover:text-[#F5F2EB]">
            <span>{title}</span>
            {active && (
              <span className="bg-[#FF2E4C] px-1.5 py-0.5 text-[9px] font-bold tracking-[0.12em] text-white">
                LOCKED
              </span>
            )}
          </div>
          <div
            className={`mt-0.5 font-mono text-xs font-bold tabular-nums tracking-wider ${valueColor}`}
          >
            {value}
            <span className="ml-1.5 font-normal text-[#8F8F99]">/ {detail}</span>
          </div>
        </div>
      </div>

      <span
        aria-hidden="true"
        className={`ml-[11px] mt-1.5 h-2.5 w-[2px] transition-colors ${
          active
            ? "bg-[#FF2E4C]"
            : "bg-white/25 group-hover:bg-[#D4FF00]"
        }`}
      />
    </button>
  );
};
