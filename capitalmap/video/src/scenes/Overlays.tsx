import React from "react";
import { Easing, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { C, FONT, MONO } from "../theme";
import { hookCardAt } from "../timing";
import { Episode, Word } from "../types";
import { HeadlineCard, MediaInset } from "./SourceCard";

const pop = (frame: number, fps: number, delay = 0) =>
  spring({ frame: frame - delay, fps, config: { damping: 14, stiffness: 140 } });

/**
 * Hook. Phase 1 (first ~3.5s): nothing but the moving map and one huge line of text in the lower middle, clear of
 * the captions up top and of the app's buttons at the bottom. Phase 2: the line shrinks into the top banner and the
 * proof comes in, the source's headline card with its lead image under it.
 */
export const Hook: React.FC<{ ep: Episode; words: Word[] }> = ({ ep, words }) => {
  const { durationInFrames } = useVideoConfig();
  const cardAt = hookCardAt(durationInFrames);
  const withImage = !!ep.source.image;
  // Older drafts have no hookText: the short on-screen headline stands in, so no video opens on a bare map.
  const hookText = ep.hookText || (ep.series ? "" : (ep.headline || "").toUpperCase().slice(0, 44));
  const stake = stakeText(ep, hookText);
  return (
    <>
      {ep.series && <SeriesTag text={ep.series} cardAt={cardAt} />}
      {ep.hookLogo && ep.company.logo ? <HookLogo src={ep.company.logo} cardAt={cardAt} /> : null}
      {hookText ? <HookBanner text={hookText} cardAt={cardAt} stake={stake} /> : stake && <StakeChip text={stake} cardAt={cardAt} top={1130} />}
      <HeadlineCard ep={ep} words={words} top={withImage ? 690 : 820} delay={cardAt} />
      {withImage && <MediaInset ep={ep} top={1040} delay={cardAt + 10} />}
    </>
  );
};

/**
 * The money on screen from frame 0: "$60M · SERIES A" in the brand green, right under the hook line, so a viewer
 * with the sound off gets the stake before the narrator reaches the number. Skipped for series episodes (the YC
 * standard deal is not news), for rounds without a sourced amount, and when the hook line already says the amount.
 */
export const stakeText = (ep: Episode, hookText: string): string => {
  if (ep.series || !ep.deal?.amount || ((ep.deal.amountValue ?? 0) < 0.95 && !/^[€£]/.test(ep.deal.amount))) return "";
  const amt = ep.deal.amount.trim().toUpperCase();
  if (hookText.toUpperCase().includes(amt)) return "";
  const round = (ep.deal.round || "").trim().toUpperCase();
  const withRound = round && !/^(UNDISCLOSED|FUNDING|FUNDING ROUND|ROUND|VENTURE ROUND)$/.test(round) ? `${amt} · ${round}` : amt;
  return withRound.length <= 22 ? withRound : amt;
};

/** The chip itself (inside the hook banner's column, or on its own when an episode has no hook line). */
const Stake: React.FC<{ text: string; opacity: number }> = ({ text, opacity }) => {
  const [amt, ...rest] = text.split(" · ");
  return (
    <div style={{ marginTop: 18, opacity, background: C.money, color: "#05080D", fontFamily: FONT, fontWeight: 900, borderRadius: 14,
      padding: "6px 26px 8px", display: "flex", alignItems: "baseline", gap: 18, boxShadow: "0 10px 40px rgba(0,0,0,0.55)" }}>
      <span style={{ fontSize: 84, letterSpacing: -3, lineHeight: 1 }}>{amt}</span>
      {rest.length > 0 && <span style={{ fontFamily: MONO, fontWeight: 800, fontSize: 40, letterSpacing: 2 }}>{rest.join(" · ")}</span>}
    </div>
  );
};

const StakeChip: React.FC<{ text: string; cardAt: number; top: number }> = ({ text, cardAt, top }) => {
  const f = useCurrentFrame();
  const o = interpolate(f, [cardAt - 6, cardAt + 4], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top, display: "flex", justifyContent: "center" }}>
      <Stake text={text} opacity={o} />
    </div>
  );
};

/** Famous-company logo already saved on the episode. No logo file means the name in the hook line stands alone. */
const HookLogo: React.FC<{ src: string; cardAt: number }> = ({ src, cardAt }) => {
  const f = useCurrentFrame();
  const o = interpolate(f, [cardAt - 6, cardAt + 4], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: 980, display: "flex", justifyContent: "center", opacity: o }}>
      <div style={{ width: 168, height: 168, borderRadius: 28, background: "#FFFFFF", display: "flex", alignItems: "center", justifyContent: "center", boxShadow: "0 14px 50px rgba(0,0,0,0.55)" }}>
        <Img src={staticFile(src)} style={{ width: 132, height: 132, objectFit: "contain" }} />
      </div>
    </div>
  );
};

/** Series label ("EXPLAINING THIS YC STARTUP") in the brand green, above the hook line until the proof comes in. */
const SeriesTag: React.FC<{ text: string; cardAt: number }> = ({ text, cardAt }) => {
  const f = useCurrentFrame();
  const o = interpolate(f, [cardAt - 6, cardAt + 4], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: 1040, display: "flex", justifyContent: "center", opacity: o }}>
      <div style={{ background: C.money, color: "#05080D", fontFamily: MONO, fontWeight: 800, fontSize: 34, letterSpacing: 3, padding: "8px 20px", borderRadius: 10 }}>
        {text}
      </div>
    </div>
  );
};

/** The hook in 3-5 words: huge mid-frame from the first frame (and on the grid cover), then the top banner. */
const HookBanner: React.FC<{ text: string; cardAt: number; stake?: string }> = ({ text, cardAt, stake }) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const clampX = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
  const out = interpolate(f, [durationInFrames - 8, durationInFrames], [1, 0], clampX);
  // Fully drawn on frame 0 (no fade-in: the first frame is what the feed judges), with a small settle.
  const settle = spring({ frame: f, fps, config: { damping: 14, stiffness: 260 } });
  const move = interpolate(f, [cardAt - 6, cardAt + 8], [0, 1], { ...clampX, easing: Easing.inOut(Easing.cubic) });
  // Width-fit: ~0.6em per uppercase character, 940px wide, at most two lines.
  const fits = (px: number, lines: number) => text.length * 0.6 * px <= 940 * lines * 0.92;
  const big = fits(132, 1) ? 132 : fits(118, 2) ? 118 : fits(96, 2) ? 96 : 80;
  const small = fits(88, 1) ? 88 : fits(72, 2) ? 72 : 58;
  const size = interpolate(move, [0, 1], [big, small]);
  const top = interpolate(move, [0, 1], [1130, 46]);
  return (
    <div style={{ position: "absolute", left: 50, right: 50, top, display: "flex", flexDirection: "column", alignItems: "center", opacity: out,
      transform: `scale(${1.06 - 0.06 * settle})`, transformOrigin: "50% 0%" }}>
      <div
        style={{
          background: "#FFFFFF",
          color: "#05080D",
          fontFamily: FONT,
          fontWeight: 900,
          fontSize: size,
          lineHeight: 1.0,
          letterSpacing: -2,
          textAlign: "center",
          padding: `${interpolate(move, [0, 1], [16, 10])}px ${interpolate(move, [0, 1], [34, 28])}px ${interpolate(move, [0, 1], [22, 14])}px`,
          borderRadius: 16,
          boxShadow: "0 14px 50px rgba(0,0,0,0.6)",
          maxWidth: 980,
        }}
      >
        {text}
      </div>
      {stake && move < 1 && <Stake text={stake} opacity={1 - move} />}
    </div>
  );
};

export const Deal: React.FC<{ ep: Episode }> = ({ ep }) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  // Euro/pound rounds carry amountValue 0 (no sourced USD figure): count up the reported amount in its own currency.
  const cur = /^[€£]/.test(ep.deal.amount) ? ep.deal.amount[0] : "$";
  const parsed = parseFloat(ep.deal.amount.replace(/[^0-9.]/g, "")) * (/B\b/i.test(ep.deal.amount) ? 1000 : /K\b/i.test(ep.deal.amount) ? 0.001 : 1);
  const v = ep.deal.amountValue || (Number.isFinite(parsed) ? parsed : 0);
  const count = interpolate(f, [0, 1.2 * fps], [0, v], { extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  const amountText = v >= 1000 ? `${cur}${(count / 1000).toFixed(count >= v ? (v % 1000 ? 1 : 0) : 1)}B` : `${cur}${count >= v ? v : Math.round(count)}M`;
  // No sourced amount (the YC explainer): the batch is the headline instead of "$0M".
  const noAmount = v < 0.95;
  const others = ep.investors.filter((i) => !i.lead).map((i) => i.name);
  const rows: [string, string, string][] = noAmount ? [
    ["BASED IN", ep.company.city.name, C.lead],
    ["WHAT THEY DO", ep.company.what, C.text],
  ] : [
    ["ROUND", ep.deal.round, C.money],
    ...(ep.deal.valuation ? ([["VALUATION", ep.deal.valuation, C.money]] as [string, string, string][]) : []),
    ["LED BY", ep.investors.filter((i) => i.lead).map((i) => i.name).join(" + ") || "Undisclosed", C.lead],
    ...(others.length ? ([["ALSO IN", others.slice(0, 3).join(", "), C.other]] as [string, string, string][]) : []),
    ["WHAT THEY DO", ep.company.what, C.text],
  ];
  // Leave room for the logo callout on the right, and spread the rows over the first half of the scene so a long
  // deal scene keeps adding information instead of sitting still.
  const finalText = noAmount ? ep.deal.round : v >= 1000 ? `${cur}${(v / 1000).toFixed(v % 1000 ? 1 : 0)}B` : `${cur}${v}M`;
  const maxW = ep.company.logo ? 640 : 900;
  const amountSize = Math.min(230, maxW / (finalText.length * 0.62));
  const span = Math.max(24, Math.min(durationInFrames * 0.5, 14 * fps));
  return (
    <div style={{ position: "absolute", left: 70, right: 70, top: 370, fontFamily: FONT, color: C.text }}>
      <div style={{ fontWeight: 800, fontSize: 44, color: C.muted }}>{ep.company.name} {noAmount ? "is" : "raised"}</div>
      <div style={{ fontWeight: 900, fontSize: amountSize, lineHeight: 1, color: C.money, letterSpacing: -6, fontVariantNumeric: "tabular-nums" }}>{noAmount ? finalText : amountText}</div>
      <div style={{ marginTop: 44, display: "flex", flexDirection: "column", gap: 24 }}>
        {rows.map(([k, val, col], i) => {
          const s = pop(f, fps, 18 + (i * span) / Math.max(1, rows.length - 1));
          return (
            <div key={k} style={{ opacity: s, transform: `translateX(${(1 - s) * -60}px)`, borderLeft: `6px solid ${col}`, paddingLeft: 26 }}>
              <div style={{ fontFamily: MONO, fontSize: 28, color: C.muted, letterSpacing: 3 }}>{k}</div>
              <div style={{ fontWeight: 800, fontSize: val.length > 34 ? 44 : 56, lineHeight: 1.1 }}>{val}</div>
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
  const top = 600;
  const bottom = 1180;
  const left = 110;
  const right = 1080 - 110;
  const slot = (right - left) / pts.length;
  const bw = slot * 0.62;
  return (
    <div style={{ position: "absolute", inset: 0, fontFamily: FONT, color: C.text }}>
      <div style={{ position: "absolute", left: 70, right: 70, top: 410, fontWeight: 900, fontSize: 62, lineHeight: 1.05 }}>{ep.chart.title}</div>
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
  const q = pop(f, fps, 0.8 * fps);
  return (
    <div style={{ position: "absolute", left: 70, right: 70, top: 380, fontFamily: FONT, color: C.text, opacity: s, transform: `translateY(${(1 - s) * 40}px)` }}>
      <div style={{ fontFamily: MONO, fontSize: 30, letterSpacing: 4, color: C.money }}>THE TAKE</div>
      <div style={{ marginTop: 24, fontWeight: 900, fontSize: ep.question ? 66 : 78, lineHeight: 1.08, letterSpacing: -1 }}>{ep.take}</div>
      {ep.question ? (
        <div style={{ marginTop: 48, opacity: q, transform: `scale(${0.92 + 0.08 * q})`, transformOrigin: "left center" }}>
          <div style={{ display: "inline-block", background: C.money, color: "#05080D", fontWeight: 900, fontSize: 52, lineHeight: 1.1, padding: "14px 26px 18px", borderRadius: 14 }}>
            {ep.question}
          </div>
          <div style={{ marginTop: 18, fontFamily: MONO, fontWeight: 800, fontSize: 34, letterSpacing: 4, color: C.text }}>YES OR NO? COMMENT BELOW</div>
        </div>
      ) : (
        <div style={{ marginTop: 60, fontWeight: 700, fontSize: 36, color: C.muted }}>Follow for one deal a day, mapped.</div>
      )}
      <div style={{ marginTop: 18, fontFamily: MONO, fontWeight: 800, fontSize: 28, letterSpacing: 6, color: C.money }}>CAPITAL MAP</div>
    </div>
  );
};
