import React, { useEffect, useRef } from "react";
import type { MacroSeriesPoint } from "../types";

interface HeroCurveCanvasProps {
  series: MacroSeriesPoint[];
}

interface Projected {
  x: number;
  y: number;
}

interface Shockwave {
  x: number;
  y: number;
  born: number;
  color: string;
}

export const HeroCurveCanvas: React.FC<HeroCurveCanvasProps> = ({ series }) => {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || series.length === 0) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const reducedMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)"
    ).matches;

    let width = 0;
    let height = 0;
    let dpr = Math.min(window.devicePixelRatio || 1, 2);

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      width = rect.width;
      height = rect.height;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.max(1, Math.floor(width * dpr));
      canvas.height = Math.max(1, Math.floor(height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };

    resize();
    window.addEventListener("resize", resize);

    let targetYaw = 0;
    let targetPitch = 0;
    let currentYaw = 0;
    let currentPitch = 0;
    let pointerX = -1;
    const waves: Shockwave[] = [];

    const onPointerMove = (e: PointerEvent) => {
      if (width === 0 || height === 0) return;
      pointerX = e.clientX;
      if (reducedMotion) return;
      const nx = (e.clientX / width - 0.5) * 2;
      const ny = (e.clientY / height - 0.5) * 2;
      targetYaw = nx * ((10 * Math.PI) / 180);
      targetPitch = -ny * ((6 * Math.PI) / 180);
    };

    const onPointerDown = (e: PointerEvent) => {
      if (reducedMotion) return;
      const colors = ["#FF2E4C", "#D4FF00", "#00E5FF"];
      waves.push({
        x: e.clientX,
        y: e.clientY,
        born: performance.now(),
        color: colors[waves.length % colors.length],
      });
    };

    window.addEventListener("pointermove", onPointerMove, { passive: true });
    window.addEventListener("pointerdown", onPointerDown, { passive: true });

    const n = series.length;
    const minVal = 0;
    const maxVal = 8.6;
    const mapY = (v: number) => ((v - minVal) / (maxVal - minVal) - 0.36) * 1.15;
    const mapX = (i: number) => ((i / Math.max(n - 1, 1)) - 0.5) * 2.75;

    const xCoords = new Float64Array(n);
    const headlineY = new Float64Array(n);
    const coreY = new Float64Array(n);
    const repoY = new Float64Array(n);
    const headlinePts: Projected[] = Array.from({ length: n }, () => ({ x: 0, y: 0 }));
    const headlineFloorPts: Projected[] = Array.from({ length: n }, () => ({ x: 0, y: 0 }));
    const corePts: Projected[] = Array.from({ length: n }, () => ({ x: 0, y: 0 }));
    const repoPts: Projected[] = Array.from({ length: n }, () => ({ x: 0, y: 0 }));

    let peakIdx = 0;
    for (let i = 0; i < n; i++) {
      xCoords[i] = mapX(i);
      headlineY[i] = mapY(series[i].Headline_CPI_YoY);
      coreY[i] = mapY(series[i].Core_CPI_YoY);
      repoY[i] = mapY(series[i].Repo_Rate);
      if (series[i].Headline_CPI_YoY > series[peakIdx].Headline_CPI_YoY) {
        peakIdx = i;
      }
    }

    const projectPoint = (
      px: number,
      py: number,
      pz: number,
      cosY: number,
      sinY: number,
      cosP: number,
      sinP: number,
      scale: number,
      ox: number,
      oy: number,
      out: Projected
    ) => {
      const x1 = px * cosY + pz * sinY;
      const z1 = -px * sinY + pz * cosY;
      const y2 = py * cosP - z1 * sinP;
      const z2 = py * sinP + z1 * cosP;
      const persp = 3.4 / Math.max(3.4 + z2, 0.6);
      out.x = ox + x1 * persp * scale;
      out.y = oy - y2 * persp * scale;
    };

    const tmpPt: Projected = { x: 0, y: 0 };
    const bandCorners: Projected[] = Array.from({ length: 4 }, () => ({ x: 0, y: 0 }));
    const y2 = mapY(2.0);
    const y6 = mapY(6.0);
    const floorY = mapY(0) - 0.08;

    let rafId = 0;
    const startTime = performance.now();

    const drawFrame = (now: number) => {
      const elapsed = (now - startTime) * 0.001;
      const drift = reducedMotion ? 0 : elapsed * 0.85;
      const scanPos = reducedMotion ? 0.62 : (elapsed * 0.16) % 1.2 - 0.1;

      if (!reducedMotion) {
        currentYaw += (targetYaw - currentYaw) * 0.06;
        currentPitch += (targetPitch - currentPitch) * 0.06;
      }

      const cosY = Math.cos(-0.26 + currentYaw);
      const sinY = Math.sin(-0.26 + currentYaw);
      const cosP = Math.cos(0.24 + currentPitch);
      const sinP = Math.sin(0.24 + currentPitch);
      const scale = Math.min(width, height * 1.35) * 0.44;
      const ox = width * 0.54;
      const oy = height * 0.57;

      ctx.clearRect(0, 0, width, height);

      // 1. Constructivist Bauhaus Geometric Background Wedges & Stencil Circles
      const cx = width * 0.74 + currentYaw * 160;
      const cy = height * 0.36 - currentPitch * 140;

      ctx.strokeStyle = "rgba(212, 255, 0, 0.12)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.arc(cx, cy, Math.min(width, height) * 0.22, 0, Math.PI * 2);
      ctx.stroke();

      ctx.save();
      ctx.translate(cx, cy);
      ctx.rotate(reducedMotion ? 0.2 : elapsed * 0.12);
      ctx.strokeStyle = "rgba(0, 229, 255, 0.16)";
      ctx.setLineDash([12, 10]);
      ctx.beginPath();
      ctx.arc(0, 0, Math.min(width, height) * 0.26, 0, Math.PI * 2);
      ctx.stroke();
      ctx.restore();

      const triX = width * 0.12 - currentYaw * 90;
      const triY = height * 0.78 + currentPitch * 70;
      ctx.strokeStyle = "rgba(255, 46, 76, 0.16)";
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(triX, triY);
      ctx.lineTo(triX + 90, triY - 120);
      ctx.lineTo(triX + 145, triY + 12);
      ctx.closePath();
      ctx.stroke();

      // 2. 3D Floor Halftone Matrix & Constructivist Grid
      for (let gx = 0; gx <= 24; gx++) {
        const x = -1.4 + (gx / 24) * 2.8;
        ctx.fillStyle = gx % 4 === 0 ? "rgba(212, 255, 0, 0.22)" : "rgba(255, 255, 255, 0.10)";
        for (let gz = 0; gz <= 4; gz++) {
          const z = -0.44 + (gz / 4) * 0.88;
          projectPoint(x, floorY, z, cosY, sinY, cosP, sinP, scale, ox, oy, tmpPt);
          ctx.fillRect(tmpPt.x - 1, tmpPt.y - 1, 2, 2);
        }
      }

      // 3. 2%–6% FIT Band Translucent Cyan Plane
      projectPoint(-1.38, y6, -0.26, cosY, sinY, cosP, sinP, scale, ox, oy, bandCorners[0]);
      projectPoint(1.38, y6, -0.26, cosY, sinY, cosP, sinP, scale, ox, oy, bandCorners[1]);
      projectPoint(1.38, y2, 0.26, cosY, sinY, cosP, sinP, scale, ox, oy, bandCorners[2]);
      projectPoint(-1.38, y2, 0.26, cosY, sinY, cosP, sinP, scale, ox, oy, bandCorners[3]);
      ctx.save();
      ctx.fillStyle = "rgba(0, 229, 255, 0.035)";
      ctx.beginPath();
      ctx.moveTo(bandCorners[0].x, bandCorners[0].y);
      ctx.lineTo(bandCorners[1].x, bandCorners[1].y);
      ctx.lineTo(bandCorners[2].x, bandCorners[2].y);
      ctx.lineTo(bandCorners[3].x, bandCorners[3].y);
      ctx.closePath();
      ctx.fill();
      ctx.strokeStyle = "rgba(0, 229, 255, 0.22)";
      ctx.lineWidth = 1;
      ctx.setLineDash([6, 6]);
      ctx.stroke();
      ctx.restore();

      // Project all monthly coordinates into pre-allocated buffers
      for (let i = 0; i < n; i++) {
        const x = xCoords[i];
        const pulseWave = reducedMotion ? 0 : Math.sin(i * 0.12 - drift) * 0.015;
        projectPoint(x, headlineY[i] + pulseWave, 0.02, cosY, sinY, cosP, sinP, scale, ox, oy, headlinePts[i]);
        projectPoint(x, floorY, 0.02, cosY, sinY, cosP, sinP, scale, ox, oy, headlineFloorPts[i]);
        projectPoint(x, coreY[i] + pulseWave * 0.6, -0.24, cosY, sinY, cosP, sinP, scale, ox, oy, corePts[i]);
        projectPoint(x, repoY[i], 0.24, cosY, sinY, cosP, sinP, scale, ox, oy, repoPts[i]);
      }

      // 4. Stencil Geometric Pillars (highlighting >6% breaches in Acid Lime / Crimson)
      ctx.save();
      for (let i = 0; i < n; i += 2) {
        const isBreach = series[i].Headline_CPI_YoY > 6.0;
        ctx.strokeStyle = isBreach
          ? "rgba(212, 255, 0, 0.26)"
          : "rgba(255, 46, 76, 0.14)";
        ctx.lineWidth = isBreach ? 2.2 : 1.2;
        ctx.beginPath();
        ctx.moveTo(headlinePts[i].x, headlinePts[i].y);
        ctx.lineTo(headlineFloorPts[i].x, headlineFloorPts[i].y);
        ctx.stroke();
      }
      ctx.restore();

      // 5. Core CPI Harmonic Ribbon (#00E5FF)
      ctx.save();
      ctx.beginPath();
      corePts.forEach((p, i) =>
        i === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y)
      );
      ctx.strokeStyle = "rgba(0, 229, 255, 0.72)";
      ctx.lineWidth = 2.0;
      ctx.stroke();
      ctx.restore();

      // 6. Headline CPI Shock Ribbon (#FF2E4C) + Chromatic Street-Art Offset Shadow
      ctx.save();
      ctx.beginPath();
      headlinePts.forEach((p, i) =>
        i === 0 ? ctx.moveTo(p.x + 3, p.y + 3) : ctx.lineTo(p.x + 3, p.y + 3)
      );
      ctx.strokeStyle = "rgba(0, 229, 255, 0.25)";
      ctx.lineWidth = 2.2;
      ctx.stroke();

      ctx.shadowColor = "rgba(255, 46, 76, 0.75)";
      ctx.shadowBlur = 14;
      ctx.strokeStyle = "#FF2E4C";
      ctx.lineWidth = 2.8;
      ctx.beginPath();
      headlinePts.forEach((p, i) =>
        i === 0 ? ctx.moveTo(p.x, p.y) : ctx.lineTo(p.x, p.y)
      );
      ctx.stroke();
      ctx.restore();

      // 7. Extruded Policy Repo Rate Staircase (#F5F2EB + Volt step dots)
      ctx.save();
      ctx.shadowColor = "rgba(245, 242, 235, 0.45)";
      ctx.shadowBlur = 8;
      ctx.strokeStyle = "#F5F2EB";
      ctx.lineWidth = 2.4;
      ctx.beginPath();
      repoPts.forEach((p, i) => {
        if (i === 0) ctx.moveTo(p.x, p.y);
        else {
          ctx.lineTo(p.x, repoPts[i - 1].y);
          ctx.lineTo(p.x, p.y);
        }
      });
      ctx.stroke();
      ctx.restore();

      // 8. Interactive Cursor Scanner & Live Nearest-Month Telemetry HUD on Canvas
      let activeIdx = Math.round(Math.max(0, Math.min(1, scanPos)) * (n - 1));
      if (pointerX >= 0) {
        let bestDist = Infinity;
        for (let i = 0; i < n; i++) {
          const d = Math.abs(headlinePts[i].x - pointerX);
          if (d < bestDist) {
            bestDist = d;
            activeIdx = i;
          }
        }
      }

      const activePt = headlinePts[activeIdx];
      const activeFloor = headlineFloorPts[activeIdx];
      const activeRepo = repoPts[activeIdx];
      const ptData = series[activeIdx];

      if (activePt && activeFloor && ptData) {
        ctx.save();
        ctx.strokeStyle = "rgba(212, 255, 0, 0.55)";
        ctx.lineWidth = 1.5;
        ctx.setLineDash([4, 4]);
        ctx.beginPath();
        ctx.moveTo(activePt.x, activeFloor.y + 18);
        ctx.lineTo(activePt.x, Math.min(activePt.y, activeRepo.y) - 24);
        ctx.stroke();
        ctx.setLineDash([]);

        // Volt diamond target at active CPI point
        ctx.fillStyle = "#D4FF00";
        ctx.translate(activePt.x, activePt.y);
        ctx.rotate(Math.PI / 4);
        ctx.fillRect(-4.5, -4.5, 9, 9);
        ctx.restore();

        // Crisp floating stencil tag near scanner
        if (pointerX >= 0) {
          ctx.save();
          ctx.font = '600 10px "JetBrains Mono", monospace';
          const tagTxt = `${ptData.label} // CPI ${ptData.Headline_CPI_YoY.toFixed(2)}% · REPO ${ptData.Repo_Rate.toFixed(2)}%`;
          const boxW = Math.ceil(ctx.measureText(tagTxt).width) + 16;
          const tagX = Math.min(Math.max(activePt.x + 12, 32), width - boxW - 24);
          const tagY = Math.max(activeFloor.y - 10, height * 0.72);
          ctx.fillStyle = "#0B0B0D";
          ctx.fillRect(tagX, tagY - 16, boxW, 22);
          ctx.strokeStyle = "#D4FF00";
          ctx.lineWidth = 1.5;
          ctx.strokeRect(tagX, tagY - 16, boxW, 22);
          ctx.fillStyle = "#D4FF00";
          ctx.fillText(tagTxt, tagX + 8, tagY - 2);
          ctx.restore();
        }
      }

      // Peak CPI 7.79% target diamond
      const pk = headlinePts[peakIdx];
      if (pk) {
        ctx.save();
        ctx.strokeStyle = "#FF2E4C";
        ctx.lineWidth = 1.8;
        ctx.beginPath();
        ctx.arc(pk.x, pk.y, 11, 0, Math.PI * 2);
        ctx.stroke();
        ctx.fillStyle = "#FFFFFF";
        ctx.beginPath();
        ctx.arc(pk.x, pk.y, 3, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }

      // Expanding geometric click shockwaves
      for (let w = waves.length - 1; w >= 0; w--) {
        const age = (now - waves[w].born) / 1000;
        if (age > 0.9) {
          waves.splice(w, 1);
          continue;
        }
        const alpha = (1 - age / 0.9) * 0.7;
        const rad = 12 + age * 140;
        ctx.save();
        ctx.strokeStyle = waves[w].color;
        ctx.globalAlpha = alpha;
        ctx.lineWidth = 2;
        ctx.beginPath();
        ctx.arc(waves[w].x, waves[w].y, rad, 0, Math.PI * 2);
        ctx.stroke();
        ctx.restore();
      }

      if (!reducedMotion) {
        rafId = requestAnimationFrame(drawFrame);
      }
    };

    rafId = requestAnimationFrame(drawFrame);

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("resize", resize);
      window.removeEventListener("pointermove", onPointerMove);
      window.removeEventListener("pointerdown", onPointerDown);
    };
  }, [series]);

  return (
    <canvas
      ref={canvasRef}
      aria-hidden="true"
      className="pointer-events-none absolute inset-0 h-full w-full"
    />
  );
};
