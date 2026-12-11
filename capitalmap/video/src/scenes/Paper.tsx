import React from "react";
import { Easing, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { displayDate } from "../dates";
import { C, FONT, MONO, SERIF } from "../theme";
import { Episode } from "../types";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const INK = "#121212";
const FADED = "#6E6A62";
const STAMP = "#C8102E";

/** The paper backdrop: warm off-white with a faint blueprint grid and darker edges (Scaled Thinking's white scenes). */
export const paperBackdrop: React.CSSProperties = {
  background: "#F2EFE7",
  backgroundImage:
    "radial-gradient(ellipse 85% 70% at 50% 45%, rgba(0,0,0,0) 55%, rgba(60,50,30,0.16) 100%), linear-gradient(rgba(30,50,90,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(30,50,90,0.06) 1px, transparent 1px)",
  backgroundSize: "100% 100%, 72px 72px, 72px 72px",
};

const toMillions = (text: string): number => {
  const n = parseFloat(text.replace(/,/g, "").replace(/[^0-9.]/g, ""));
  if (!Number.isFinite(n)) return NaN;
  if (/\d\s*(B|bn|billion)\b/i.test(text)) return n * 1000;
  if (/\d\s*(K|thousand)\b/i.test(text)) return n / 1000;
  return n;
};

/** Rubber-stamp ink: rough edges and speckled gaps, drawn by an SVG filter so the stamp never looks like a flat box. */
const InkFilter: React.FC<{ id: string; seed: number }> = ({ id, seed }) => (
  <svg width={0} height={0} style={{ position: "absolute" }}>
    <filter id={id} x="-10%" y="-10%" width="120%" height="120%">
      <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves={2} seed={seed} result="grain" />
      <feDisplacementMap in="SourceGraphic" in2="grain" scale={3} xChannelSelector="R" yChannelSelector="G" result="rough" />
      <feTurbulence type="fractalNoise" baseFrequency="0.045" numOctaves={3} seed={seed + 7} result="blot" />
      <feColorMatrix in="blot" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -1.7 1.5" result="mask" />
      <feComposite in="rough" in2="mask" operator="in" />
    </filter>
  </svg>
);

/**
 * A rubber stamp that slams onto the page at `at` frames: it drops from 2.4x, overshoots a touch and sits at an
 * angle, with ink texture. `kick` (0..1, decaying) is returned so the page can shake on impact.
 */
export const stampKick = (f: number, at: number) => {
  const d = f - at;
  if (d < 6 || d > 16) return 0;
  return Math.exp(-(d - 6) / 3) * Math.cos((d - 6) * 2.2);
};

export const Stamp: React.FC<{ lines: string[]; at: number; angle?: number; color?: string }> = ({ lines, at, angle = -9, color = STAMP }) => {
  const f = useCurrentFrame();
  if (f < at) return null;
  const drop = interpolate(f, [at, at + 6], [2.4, 0.97], { ...clamp, easing: Easing.in(Easing.quad) });
  const settle = interpolate(f, [at + 6, at + 10], [0.97, 1], clamp);
  const s = f < at + 6 ? drop : settle;
  const o = interpolate(f, [at, at + 4], [0, 0.92], clamp);
  const longest = Math.max(...lines.map((l) => l.length));
  const size = longest > 16 ? 52 : longest > 11 ? 62 : 72;
  return (
    <div style={{ transform: `rotate(${angle}deg) scale(${s})`, opacity: o, transformOrigin: "50% 50%" }}>
      <InkFilter id="capmap-ink" seed={11} />
      <div style={{ filter: "url(#capmap-ink)", border: `8px solid ${color}`, outline: `3px solid ${color}`, outlineOffset: 8, borderRadius: 10, padding: "14px 30px", color, fontFamily: FONT, fontWeight: 900, fontSize: size, lineHeight: 1.04, letterSpacing: 2, textAlign: "center", textTransform: "uppercase" }}>
        {lines.map((l, i) => (
          <div key={i} style={{ fontSize: i === 0 && lines.length > 1 ? size * 0.52 : size, letterSpacing: i === 0 && lines.length > 1 ? 8 : 2 }}>{l}</div>
        ))}
      </div>
    </div>
  );
};

/** One receipt line: label, dotted leader, value. */
const Line: React.FC<{ label: string; value: string; s: number; strong?: boolean }> = ({ label, value, s, strong }) => (
  <div style={{ opacity: s, transform: `translateX(${(1 - s) * -30}px)`, display: "flex", alignItems: "baseline", gap: 14, fontFamily: MONO, fontSize: 30, color: INK, marginTop: 18 }}>
    <div style={{ fontWeight: 700, letterSpacing: 2, color: FADED, flexShrink: 0 }}>{label}</div>
    <div style={{ flex: 1, borderBottom: `3px dotted rgba(18,18,18,0.35)`, transform: "translateY(-6px)", minWidth: 30 }} />
    <div style={{ fontFamily: FONT, fontWeight: strong ? 900 : 800, fontSize: value.length > 30 ? 30 : value.length > 20 ? 36 : 42, maxWidth: 660, textAlign: "right", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{value}</div>
  </div>
);

/**
 * The deal on paper (the reels' white "receipt" scenes): logo and name, the amount as a giant ink figure counting
 * up, a tick ruler from the raise to the valuation, receipt lines with dotted leaders, and a red ink stamp naming
 * the lead that slams on while the page shakes. Every figure comes from the episode's sourced fields.
 */
export const DealPaper: React.FC<{ ep: Episode }> = ({ ep }) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const cur = /^[€£]/.test(ep.deal.amount) ? ep.deal.amount[0] : "$";
  const parsed = toMillions(ep.deal.amount);
  const v = ep.deal.amountValue || (Number.isFinite(parsed) ? parsed : 0);
  const noAmount = v < 0.95;
  const count = interpolate(f, [4, 4 + 1.1 * fps], [0, v], { ...clamp, easing: Easing.out(Easing.cubic) });
  const billions = v >= 1000;
  const digits = billions ? (count / 1000).toFixed(count >= v ? (v % 1000 ? 1 : 0) : 1) : `${count >= v ? v : Math.round(count)}`;
  const finalDigits = billions ? (v / 1000).toFixed(v % 1000 ? 1 : 0) : `${v}`;
  const numSize = Math.min(300, 780 / Math.max(1, finalDigits.length * 0.62));
  const valM = ep.deal.valuation ? toMillions(ep.deal.valuation) : NaN;
  const ladder = !noAmount && Number.isFinite(valM) && valM > v;
  const fill = ladder ? Math.max(0.03, Math.min(1, v / valM)) : 0;
  const grow = interpolate(f, [0.9 * fps, 2 * fps], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });

  const leads = ep.investors.filter((i) => i.lead).map((i) => i.name);
  const others = ep.investors.filter((i) => !i.lead).map((i) => i.name);
  const pop = (d: number) => spring({ frame: f - d, fps, config: { damping: 16, stiffness: 150 } });
  const stampAt = Math.round(Math.min(Math.max(1.9 * fps, durationInFrames * 0.4), Math.max(8, durationInFrames - 1.4 * fps)));
  const kick = stampKick(f, stampAt);
  const out = interpolate(f, [durationInFrames - 8, durationInFrames], [1, 0], clamp);
  const enter = pop(0);

  const lines: { label: string; value: string; strong?: boolean }[] = [
    { label: "ROUND", value: ep.deal.round },
    ...(noAmount ? [] : [{ label: "RAISED", value: ep.deal.amount, strong: true }]),
    ...(ep.deal.valuation ? [{ label: "VALUED AT", value: ep.deal.valuation }] : []),
    ...(leads.length ? [{ label: leads.length > 1 ? "LED BY" : "LEAD", value: leads.join(", ") }] : []),
    ...(others.length ? [{ label: "WITH", value: others.slice(0, 3).join(", ") + (others.length > 3 ? ` +${others.length - 3}` : "") }] : []),
  ];
  const short = (n: string) => (n.replace(/ \(.*\)$/, "").length > 14 ? n.split(" ")[0] : n.replace(/ \(.*\)$/, ""));
  const stampLines = leads.length ? [leads.length > 1 ? "CO-LED BY" : "LED BY", short(leads[0])] : [ep.deal.round];

  return (
    <div style={{ position: "absolute", inset: 0, opacity: out, transform: `translate(${kick * 9}px, ${kick * -6}px)` }}>
      <div style={{ position: "absolute", left: 70, right: 70, top: 300, opacity: enter, transform: `translateY(${(1 - enter) * 60}px)`, color: INK }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontFamily: MONO, fontWeight: 800, fontSize: 22, letterSpacing: 3, color: FADED }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <div style={{ width: 12, height: 12, borderRadius: 6, background: C.money }} />
            DEAL RECEIPT
          </div>
          <div>{displayDate(ep.source.published) || ep.date}</div>
        </div>
        <div style={{ marginTop: 14, height: 4, background: INK }} />

        <div style={{ marginTop: 30, display: "flex", alignItems: "center", gap: 26 }}>
          <div style={{ width: 120, height: 120, borderRadius: 26, background: "#FFFFFF", border: `3px solid ${INK}`, display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0, overflow: "hidden", boxShadow: "8px 8px 0 rgba(18,18,18,0.9)" }}>
            {ep.company.logo ? (
              <Img src={staticFile(ep.company.logo)} style={{ width: 92, height: 92, objectFit: "contain" }} />
            ) : (
              <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 50 }}>{ep.company.name.replace(/[^A-Za-z0-9]/g, "").slice(0, 2).toUpperCase()}</div>
            )}
          </div>
          <div style={{ minWidth: 0 }}>
            <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: ep.company.name.length > 16 ? 56 : 68, lineHeight: 1, letterSpacing: -1.5 }}>{ep.company.name}</div>
            <div style={{ marginTop: 8, fontFamily: SERIF, fontWeight: 500, fontStyle: "italic", fontSize: 30, lineHeight: 1.2, color: FADED, display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" }}>{ep.company.what}</div>
          </div>
        </div>

        {noAmount ? (
          <div style={{ marginTop: 40, fontFamily: FONT, fontWeight: 900, fontSize: 130, lineHeight: 1, letterSpacing: -4 }}>{ep.deal.round}</div>
        ) : (
          <div style={{ marginTop: 26, display: "flex", alignItems: "flex-end", gap: 24 }}>
            <div style={{ display: "flex", alignItems: "flex-start" }}>
              <div style={{ fontFamily: FONT, fontWeight: 800, fontSize: numSize * 0.42, lineHeight: 1, marginTop: numSize * 0.1 }}>{cur}</div>
              <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: numSize, lineHeight: 0.9, letterSpacing: -numSize * 0.045, fontVariantNumeric: "tabular-nums" }}>{digits}</div>
            </div>
            <div style={{ paddingBottom: numSize * 0.1 }}>
              <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 36, letterSpacing: 4 }}>{billions ? "BILLION" : "MILLION"}</div>
              <div style={{ marginTop: 10, display: "inline-block", fontFamily: MONO, fontWeight: 800, fontSize: 24, letterSpacing: 2, color: "#FFFFFF", background: INK, borderRadius: 6, padding: "5px 12px" }}>{ep.deal.round.toUpperCase()}</div>
            </div>
          </div>
        )}

        {ladder && (
          <div style={{ marginTop: 26, opacity: pop(14) }}>
            <div style={{ position: "relative", height: 48 }}>
              {Array.from({ length: 41 }, (_, k) => (
                <div key={k} style={{ position: "absolute", left: `${(k / 40) * 100}%`, bottom: 0, width: 3, height: k % 10 === 0 ? 34 : k % 5 === 0 ? 22 : 13, background: k / 40 <= fill * grow ? "#0E9F63" : "rgba(18,18,18,0.45)" }} />
              ))}
              <div style={{ position: "absolute", left: 0, bottom: -8, height: 6, width: `${fill * grow * 100}%`, background: "#0E9F63" }} />
            </div>
            <div style={{ marginTop: 18, display: "flex", justifyContent: "space-between", fontFamily: MONO, fontWeight: 800, fontSize: 21, letterSpacing: 1.5 }}>
              <div style={{ color: "#0E9F63" }}>{ep.deal.amount} RAISED</div>
              <div>VALUED AT {ep.deal.valuation}</div>
            </div>
          </div>
        )}

        <div style={{ marginTop: 26, height: 2, background: "rgba(18,18,18,0.25)" }} />
        {lines.map((l, i) => (
          <Line key={l.label} {...l} s={pop(20 + i * 6)} />
        ))}
        <div style={{ marginTop: 26, fontFamily: MONO, fontSize: 17, letterSpacing: 1.5, color: FADED, opacity: pop(40) }}>
          SOURCE: {ep.source.name.replace(/ \(.*\)$/, "").toUpperCase()} · FIGURES AS REPORTED
        </div>
      </div>
      <div style={{ position: "absolute", right: 96, top: noAmount ? 900 : 1290, pointerEvents: "none" }}>
        <Stamp lines={stampLines} at={stampAt} />
      </div>
    </div>
  );
};
