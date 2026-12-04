import React from "react";
import { Easing, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { C, FONT, MONO } from "../theme";
import { Episode } from "../types";
import { SourceCard } from "./SourceCard";

const pop = (frame: number, fps: number, delay = 0) =>
  spring({ frame: frame - delay, fps, config: { damping: 14, stiffness: 140 } });

export const Hook: React.FC<{ ep: Episode }> = ({ ep }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const words = ep.headline.split(" ");
  return (
    <div style={{ position: "absolute", left: 70, right: 70, top: 330, fontFamily: FONT, color: C.text }}>
      <div
        style={{
          display: "inline-block",
          padding: "12px 24px",
          borderRadius: 12,
          background: C.money,
          color: C.bg0,
          fontWeight: 900,
          fontSize: 34,
          letterSpacing: 3,
          transform: `scale(${pop(f, fps)})`,
          transformOrigin: "left center",
        }}
      >
        {ep.kicker}
      </div>
      <div style={{ marginTop: 36, fontWeight: 900, fontSize: 92, lineHeight: 1.02, letterSpacing: -2 }}>
        {words.map((w, i) => {
          const s = pop(f, fps, 4 + i * 2);
          return (
            <span key={i} style={{ display: "inline-block", marginRight: 22, opacity: s, transform: `translateY(${(1 - s) * 40}px)` }}>
              {w}
            </span>
          );
        })}
      </div>
      <div style={{ position: "absolute", left: -70, right: -70, top: 0 }}>
        <SourceCard ep={ep} top={ep.headline.length > 22 ? 330 : 240} />
      </div>
    </div>
  );
};

export const Deal: React.FC<{ ep: Episode }> = ({ ep }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const count = interpolate(f, [0, 1.2 * fps], [0, ep.deal.amountValue], { extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  const amountText = ep.deal.amountValue >= 1000 ? `$${(count / 1000).toFixed(count >= ep.deal.amountValue ? (ep.deal.amountValue % 1000 ? 1 : 0) : 1)}B` : `$${Math.round(count)}M`;
  const rows: [string, string][] = [
    ["ROUND", ep.deal.round],
    ...(ep.deal.valuation ? ([["VALUATION", ep.deal.valuation]] as [string, string][]) : []),
    ["LED BY", ep.investors.filter((i) => i.lead).map((i) => i.name).join(" + ") || "Undisclosed"],
  ];
  return (
    <div style={{ position: "absolute", left: 70, right: 70, top: 360, fontFamily: FONT, color: C.text }}>
      <div style={{ fontWeight: 800, fontSize: 44, color: C.muted }}>{ep.company.name} raised</div>
      <div style={{ fontWeight: 900, fontSize: 230, lineHeight: 1, color: C.money, letterSpacing: -6, fontVariantNumeric: "tabular-nums" }}>{amountText}</div>
      <div style={{ marginTop: 50, display: "flex", flexDirection: "column", gap: 26 }}>
        {rows.map(([k, v], i) => {
          const s = pop(f, fps, 18 + i * 8);
          return (
            <div key={k} style={{ opacity: s, transform: `translateX(${(1 - s) * -60}px)`, borderLeft: `6px solid ${i === 2 ? C.lead : C.money}`, paddingLeft: 26 }}>
              <div style={{ fontFamily: MONO, fontSize: 28, color: C.muted, letterSpacing: 3 }}>{k}</div>
              <div style={{ fontWeight: 800, fontSize: 56, lineHeight: 1.1 }}>{v}</div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

export const Chart: React.FC<{ ep: Episode }> = ({ ep }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (!ep.chart) return null;
  const pts = ep.chart.points;
  const max = Math.max(...pts.map((p) => p.value));
  const top = 560;
  const bottom = 1180;
  const left = 110;
  const right = 1080 - 110;
  const slot = (right - left) / pts.length;
  const bw = slot * 0.62;
  return (
    <div style={{ position: "absolute", inset: 0, fontFamily: FONT, color: C.text }}>
      <div style={{ position: "absolute", left: 70, right: 70, top: 330, fontWeight: 900, fontSize: 62, lineHeight: 1.05 }}>{ep.chart.title}</div>
      <svg width={1080} height={1920} style={{ position: "absolute", inset: 0 }}>
        <line x1={left - 20} x2={right + 20} y1={bottom} y2={bottom} stroke={C.muted} strokeOpacity={0.5} strokeWidth={3} />
        {pts.map((p, i) => {
          const g = interpolate(f, [8 + i * 7, 8 + i * 7 + 0.7 * fps], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
          const h = ((bottom - top) * p.value) / max * g;
          const x = left + slot * i + (slot - bw) / 2;
          const col = p.highlight ? C.money : "#3A6EA8";
          return (
            <g key={i}>
              <rect x={x} y={bottom - h} width={bw} height={h} rx={10} fill={col} />
              <text x={x + bw / 2} y={bottom - h - 22} textAnchor="middle" fontWeight={900} fontSize={p.highlight ? 54 : 42} fill={p.highlight ? C.money : C.text} opacity={g}>
                {p.display}
              </text>
              <text x={x + bw / 2} y={bottom + 52} textAnchor="middle" fontFamily={MONO} fontSize={28} fill={C.muted}>
                {p.label}
              </text>
            </g>
          );
        })}
      </svg>
      {ep.chart.footnote && (
        <div style={{ position: "absolute", left: 70, right: 70, top: 1250, fontFamily: MONO, fontSize: 24, color: C.muted, textAlign: "center" }}>{ep.chart.footnote}</div>
      )}
    </div>
  );
};

export const Take: React.FC<{ ep: Episode }> = ({ ep }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = pop(f, fps);
  return (
    <div style={{ position: "absolute", left: 70, right: 70, top: 380, fontFamily: FONT, color: C.text, opacity: s, transform: `translateY(${(1 - s) * 40}px)` }}>
      <div style={{ fontFamily: MONO, fontSize: 30, letterSpacing: 4, color: C.money }}>THE TAKE</div>
      <div style={{ marginTop: 24, fontWeight: 900, fontSize: 78, lineHeight: 1.08, letterSpacing: -1 }}>{ep.take}</div>
      <div style={{ marginTop: 60, fontWeight: 700, fontSize: 36, color: C.muted }}>Follow for one deal a day, mapped.</div>
    </div>
  );
};
