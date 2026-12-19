import React from "react";
import { Easing, Img, OffthreadVideo, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { barHeights } from "../compare";
import { hasMedia } from "../media";
import { FONT, MONO } from "../theme";
import { Beat, Diagram, DiagramIcon, DiagramItem, Word } from "../types";
import { useLook } from "../look";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/** Page and card colours from the look (look.tsx). INK is ink on the page; CINK is ink inside a card. On the classic
 * beige page the two are the same; on the pastel look's dark page, ink is cream and the cards are cream with navy ink. */
const usePalette = () => {
  const L = useLook();
  const dark = L.darkPage;
  return {
    dark, INK: L.ink, FADED: L.faded, GREEN: L.pageGreen, RED: L.red, CARD: L.cardBg, CHI: L.cardHi, CINK: L.cardInk,
    CGREEN: dark ? "#2E8B4E" : L.pageGreen, CBORDER: L.cardBorder, CSHADOW: L.cardShadow, RULE: L.rule, TAPE: L.tape,
    EDGE: dark ? L.cardBg : L.ink, SHADE: dark ? L.shade : L.ink,
  };
};

/** The stage on the deal paper, under the receipt and above the captions. */
export const STAGE = { left: 50, top: 720, width: 980, height: 760 };

/**
 * Line icons in ink on a 48 unit grid. Every shape carries pathLength=1 so it can draw itself on: `p` 0..1.
 * Kept to plain strokes so they read as a hand drawing on paper, not a clip-art sticker.
 */
const ICON: Record<DiagramIcon, (accent: string, card: string) => React.ReactNode> = {
  chip: (a) => (
    <>
      <rect x={13} y={13} width={22} height={22} rx={3} />
      <rect x={19} y={19} width={10} height={10} rx={1} stroke={a} />
      <path d="M18 13V7M24 13V7M30 13V7M18 41V35M24 41V35M30 41V35M13 18H7M13 24H7M13 30H7M41 18H35M41 24H35M41 30H35" />
    </>
  ),
  model: (a, c) => (
    <>
      <path d="M10 14L24 10M10 14L24 24M10 24L24 10M10 24L24 24M10 24L24 38M10 34L24 24M10 34L24 38M24 10L38 24M24 24L38 24M24 38L38 24" />
      <circle cx={10} cy={14} r={3.2} fill={c} />
      <circle cx={10} cy={24} r={3.2} fill={c} />
      <circle cx={10} cy={34} r={3.2} fill={c} />
      <circle cx={24} cy={10} r={3.2} fill={c} />
      <circle cx={24} cy={24} r={3.2} fill={c} />
      <circle cx={24} cy={38} r={3.2} fill={c} />
      <circle cx={38} cy={24} r={4} fill={a} stroke={a} />
    </>
  ),
  agent: (a) => (
    <>
      <rect x={10} y={16} width={28} height={22} rx={6} />
      <path d="M24 16V10" />
      <circle cx={24} cy={8} r={2.6} stroke={a} />
      <circle cx={18} cy={26} r={2.8} fill={a} stroke={a} />
      <circle cx={30} cy={26} r={2.8} fill={a} stroke={a} />
      <path d="M19 33H29M10 25H6M42 25H38" />
    </>
  ),
  shield: (a) => (
    <>
      <path d="M24 6L39 12V23C39 32 32.5 38.5 24 42C15.5 38.5 9 32 9 23V12Z" />
      <path d="M17 24L22 29L31 19" stroke={a} />
    </>
  ),
  document: (a) => (
    <>
      <path d="M12 6H29L37 14V42H12Z" />
      <path d="M29 6V14H37" />
      <path d="M17 21H32M17 27H32M17 33H26" stroke={a} />
    </>
  ),
  database: (a) => (
    <>
      <ellipse cx={24} cy={12} rx={13} ry={5} />
      <path d="M11 12V36C11 39 17 41 24 41C31 41 37 39 37 36V12" />
      <path d="M11 24C11 27 17 29 24 29C31 29 37 27 37 24" stroke={a} />
    </>
  ),
  tool: (a) => (
    <>
      <path d="M30 8C25 8 22 13 24 17L9 32C7.5 33.5 7.5 36 9 37.5L10.5 39C12 40.5 14.5 40.5 16 39L31 24C35 26 40 23 40 18L35 21L31 17L34 12Z" />
      <circle cx={12.5} cy={35.5} r={1.5} stroke={a} />
    </>
  ),
  user: (a) => (
    <>
      <circle cx={24} cy={16} r={7} />
      <path d="M10 41C10 32 16 27 24 27C32 27 38 32 38 41" />
      <path d="M20 16H28" stroke={a} />
    </>
  ),
  app: (a) => (
    <>
      <rect x={7} y={9} width={34} height={30} rx={4} />
      <path d="M7 17H41" />
      <circle cx={12} cy={13} r={1} stroke={a} />
      <circle cx={16} cy={13} r={1} stroke={a} />
      <path d="M13 24H27M13 30H35" stroke={a} />
    </>
  ),
  server: (a) => (
    <>
      <rect x={9} y={8} width={30} height={13} rx={2} />
      <rect x={9} y={27} width={30} height={13} rx={2} />
      <circle cx={15} cy={14.5} r={1.6} stroke={a} />
      <circle cx={15} cy={33.5} r={1.6} stroke={a} />
      <path d="M22 14.5H33M22 33.5H33M24 21V27" />
    </>
  ),
  money: (a) => (
    <>
      <circle cx={24} cy={24} r={16} />
      <path d="M29 17C27 15.5 21 15 19.5 18.5C18 22.5 30 22.5 29 28.5C28 32.5 21.5 32.5 18.5 30.5M24 12V36" stroke={a} />
    </>
  ),
  globe: (a) => (
    <>
      <circle cx={24} cy={24} r={16} />
      <ellipse cx={24} cy={24} rx={7} ry={16} stroke={a} />
      <path d="M8 24H40M10 16H38M10 32H38" />
    </>
  ),
  lock: (a) => (
    <>
      <rect x={10} y={21} width={28} height={20} rx={3} />
      <path d="M16 21V15C16 10 20 7 24 7C28 7 32 10 32 15V21" />
      <path d="M24 29V34" stroke={a} />
    </>
  ),
  alert: (a) => (
    <>
      <path d="M24 7L42 39H6Z" />
      <path d="M24 18V29M24 33V34" stroke={a} />
    </>
  ),
  check: (a) => (
    <>
      <circle cx={24} cy={24} r={16} />
      <path d="M16 24L22 30L33 18" stroke={a} />
    </>
  ),
  chat: (a) => (
    <>
      <path d="M8 12C8 9.8 9.8 8 12 8H36C38.2 8 40 9.8 40 12V28C40 30.2 38.2 32 36 32H20L12 39V32C9.8 32 8 30.2 8 28Z" />
      <path d="M15 17H33M15 23H27" stroke={a} />
    </>
  ),
  code: (a) => (
    <>
      <path d="M16 14L6 24L16 34M32 14L42 24L32 34" />
      <path d="M27 10L21 38" stroke={a} />
    </>
  ),
  bolt: (a) => <path d="M27 5L11 27H23L20 43L37 20H25Z" stroke={a} />,
  rocket: (a) => (
    <>
      <path d="M24 5C31 11 33 20 31 30H17C15 20 17 11 24 5Z" />
      <circle cx={24} cy={17} r={3.5} stroke={a} />
      <path d="M17 24L11 31V36L17 32M31 24L37 31V36L31 32M21 34L24 42L27 34" />
    </>
  ),
  factory: (a) => (
    <>
      <path d="M6 41V22L16 28V22L26 28V22L36 28V8H42V41Z" />
      <path d="M12 35H17M22 35H27M32 35H37" stroke={a} />
    </>
  ),
  heart: (a) => <path d="M24 40C11 31 7 24 7 18C7 12 11.5 8 16.5 8C20 8 22.5 10 24 13C25.5 10 28 8 31.5 8C36.5 8 41 12 41 18C41 24 37 31 24 40Z" stroke={a} />,
  car: (a, c) => (
    <>
      <path d="M6 31V25L11 15H37L42 25V31Z" />
      <path d="M13 15L10 25H38L35 15" />
      <circle cx={14} cy={33} r={4} fill={c} stroke={a} />
      <circle cx={34} cy={33} r={4} fill={c} stroke={a} />
    </>
  ),
  plane: (a) => (
    <>
      <path d="M24 5C22 5 21 7 21 9V18L6 27V31L21 26V35L16 39V42L24 40L32 42V39L27 35V26L42 31V27L27 18V9C27 7 26 5 24 5Z" />
      <path d="M21 18L27 18" stroke={a} />
    </>
  ),
  cart: (a) => (
    <>
      <path d="M5 9H11L16 31H37L41 15H13" />
      <circle cx={19} cy={38} r={3} stroke={a} />
      <circle cx={34} cy={38} r={3} stroke={a} />
    </>
  ),
};

/** One icon, drawing itself on as `p` goes 0 to 1. */
export const Icon: React.FC<{ name: DiagramIcon; size: number; p: number; accent?: string; color?: string; card?: string }> = ({ name, size, p, accent: accentProp, color: colorProp, card: cardProp }) => {
  const { GREEN, INK, CARD } = usePalette();
  const accent = accentProp ?? GREEN;
  const color = colorProp ?? INK;
  const el = (ICON[name] || ICON.check)(accent, cardProp ?? CARD) as React.ReactElement<{ children?: React.ReactNode }>;
  const parts = el.type === React.Fragment ? React.Children.toArray(el.props.children) : [el];
  const off = 1 - Math.max(0, Math.min(1, p));
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" style={{ overflow: "visible", display: "block" }}>
      <g fill="none" stroke={color} strokeWidth={3.2} strokeLinecap="round" strokeLinejoin="round">
        {parts.map((c, i) =>
          React.isValidElement(c) ? React.cloneElement(c as React.ReactElement<Record<string, unknown>>, { key: i, pathLength: 1, strokeDasharray: 1, strokeDashoffset: off }) : c,
        )}
      </g>
    </svg>
  );
};

/**
 * Where each item appears (frames from the beat start). The first one is up at once, so the stage is never bare;
 * the rest land when the narrator says them, or evenly, and every item is up by 60% of the line, so a word said
 * late (or out of order) never leaves a half-built drawing on screen.
 */
export const itemTimes = (items: DiagramItem[], words: Word[], from: number, to: number, fps: number): number[] => {
  const dur = Math.max(0.6, to - from);
  const n = items.length;
  const step = 0.38;
  const cap = Math.max(0.15 + step * (n - 1), Math.min(dur * 0.6, dur - 0.6));
  const inBeat = words.filter((w) => w.start >= from - 0.05 && w.start < to);
  const norm = (t: string) => t.toLowerCase().replace(/[^a-z0-9$%]/g, "");
  const out: number[] = [];
  items.forEach((it, i) => {
    if (i === 0) {
      out.push(Math.round(0.15 * fps));
      return;
    }
    const prev = out[i - 1] / fps;
    const even = 0.15 + ((cap - 0.15) * i) / Math.max(1, n - 1);
    const tokens = `${it.label} ${it.value || ""}`.split(/\s+/).map(norm).filter((t) => t.length >= 3);
    const hit = inBeat.find((w) => w.start - from > prev && tokens.some((t) => norm(w.text).startsWith(t.slice(0, Math.min(6, t.length)))));
    const want = hit ? hit.start - from - 0.12 : even;
    out.push(Math.round(Math.min(Math.max(want, prev + step), cap + 0.0001, dur - 0.3) * fps));
  });
  return out;
};

const pop = (f: number, at: number, fps: number) => spring({ frame: f - at, fps, config: { damping: 15, stiffness: 170 } });
const drawP = (f: number, at: number, len = 14) => interpolate(f, [at, at + len], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });

/** A white card with an ink border and a hard offset shadow: one item of a diagram. */
const ItemCard: React.FC<{ item: DiagramItem; w: number; h: number; s: number; draw: number; dead?: number; horizontal?: boolean; highlight?: boolean }> = ({ item, w, h, s, draw, dead = 0, horizontal, highlight }) => {
  const { CARD, CHI, CINK, CGREEN, CBORDER, CSHADOW, RED } = usePalette();
  const iconSize = horizontal ? Math.min(h - 34, 84) : Math.min(w * 0.5, h * 0.46, 150);
  const label = item.label.toUpperCase();
  const labelSize = horizontal ? (label.length > 18 ? 32 : 38) : label.length > 14 ? 30 : label.length > 9 ? 35 : 40;
  return (
    <div style={{ position: "relative", width: w, height: h, opacity: Math.min(1, s * 1.4), transform: `translateY(${(1 - s) * 40}px) scale(${0.9 + 0.1 * s})` }}>
      <div
        style={{
          position: "absolute", inset: 0, background: highlight ? CHI : CARD, border: CBORDER, borderRadius: 18,
          boxShadow: CSHADOW, display: "flex", flexDirection: horizontal ? "row" : "column", alignItems: "center",
          justifyContent: horizontal ? "flex-start" : "center", gap: horizontal ? 26 : 14, padding: horizontal ? "0 30px" : 14,
          filter: dead > 0 ? `grayscale(${dead})` : undefined,
        }}
      >
        <Icon name={item.icon} size={iconSize} p={draw} color={CINK} accent={CGREEN} />
        <div style={{ display: "flex", flexDirection: "column", alignItems: horizontal ? "flex-start" : "center", minWidth: 0 }}>
          <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: labelSize, lineHeight: 1.02, letterSpacing: -0.5, color: CINK, textAlign: horizontal ? "left" : "center" }}>{label}</div>
          {item.value ? <div style={{ marginTop: 6, fontFamily: MONO, fontWeight: 800, fontSize: 26, color: CGREEN, letterSpacing: 1 }}>{item.value.toUpperCase()}</div> : null}
        </div>
      </div>
      {dead > 0 && (
        <svg width={w} height={h} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
          <path d={`M${w * 0.26} ${h * 0.1}L${w * 0.74} ${h * 0.58}M${w * 0.74} ${h * 0.1}L${w * 0.26} ${h * 0.58}`} stroke={RED} strokeWidth={12} strokeLinecap="round" fill="none" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - dead} opacity={0.92} />
        </svg>
      )}
    </div>
  );
};

/** An ink arrow that draws on; a green packet rides it once it is drawn. Red with a stop bar when blocked. */
const Arrow: React.FC<{ x1: number; y1: number; x2: number; y2: number; p: number; blocked?: number; packet?: number }> = ({ x1, y1, x2, y2, p, blocked = 0, packet }) => {
  const { RED, INK, GREEN, SHADE } = usePalette();
  const color = blocked > 0.5 ? RED : INK;
  const ang = Math.atan2(y2 - y1, x2 - x1);
  const hx = x2 - Math.cos(ang) * 4;
  const hy = y2 - Math.sin(ang) * 4;
  const head = (s: number) => `${hx - Math.cos(ang - 0.5) * 22 * s},${hy - Math.sin(ang - 0.5) * 22 * s} ${hx},${hy} ${hx - Math.cos(ang + 0.5) * 22 * s},${hy - Math.sin(ang + 0.5) * 22 * s}`;
  const mx = (x1 + x2) / 2;
  const my = (y1 + y2) / 2;
  const nx = -Math.sin(ang);
  const ny = Math.cos(ang);
  return (
    <g>
      <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={color} strokeWidth={6} strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - p} />
      {p > 0.85 && <polyline points={head(Math.min(1, (p - 0.85) / 0.15))} fill="none" stroke={color} strokeWidth={6} strokeLinecap="round" strokeLinejoin="round" />}
      {packet !== undefined && blocked < 0.5 && p >= 1 && (
        <circle cx={x1 + (x2 - x1) * packet} cy={y1 + (y2 - y1) * packet} r={10} fill={GREEN} stroke={SHADE} strokeWidth={3} />
      )}
      {blocked > 0 && (
        <g opacity={blocked}>
          <line x1={mx - nx * 40 * blocked} y1={my - ny * 40 * blocked} x2={mx + nx * 40 * blocked} y2={my + ny * 40 * blocked} stroke={RED} strokeWidth={12} strokeLinecap="round" />
        </g>
      )}
    </g>
  );
};

/** Steps left to right (up to 3) or top to bottom (4): input, check, action. A blocked step gets a red bar and an X. */
const Flow: React.FC<{ d: Diagram; at: number[]; f: number; fps: number; dur: number }> = ({ d, at, f, fps, dur }) => {
  const items = d.items.slice(0, 4);
  const n = items.length;
  const vertical = n > 3;
  const gap = vertical ? 46 : 64;
  const w = vertical ? 720 : (STAGE.width - gap * (n - 1)) / n;
  const h = vertical ? (STAGE.height - 70 - gap * (n - 1)) / n : Math.min(360, w * 1.2);
  const top0 = vertical ? 70 : 70 + (STAGE.height - 70 - h) / 2 - 20;
  const left0 = vertical ? (STAGE.width - w) / 2 : 0;
  const pos = (i: number) => (vertical ? { x: left0, y: top0 + i * (h + gap) } : { x: i * (w + gap), y: top0 });
  const blocked = d.blocked ?? -1;
  // The stop lands a beat after the blocked step appears.
  const stopAt = blocked >= 0 && blocked < n ? at[blocked] + Math.round(0.45 * fps) : 1e6; // interpolate refuses Infinity
  const stop = interpolate(f, [stopAt, stopAt + 8], [0, 1], clamp);
  const loop = Math.round(1.1 * fps);
  return (
    <>
      <svg width={STAGE.width} height={STAGE.height} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
        {items.slice(1).map((_, k) => {
          const i = k + 1;
          const a = pos(i - 1);
          const b = pos(i);
          const [x1, y1, x2, y2] = vertical
            ? [a.x + w / 2, a.y + h + 6, b.x + w / 2, b.y - 10]
            : [a.x + w + 10, a.y + h / 2, b.x - 14, b.y + h / 2];
          const drawn = drawP(f, at[i] - 6, 10);
          const done = at[n - 1] + 14;
          const packet = f > done ? ((f - done) % loop) / loop : undefined;
          return <Arrow key={i} x1={x1} y1={y1} x2={x2} y2={y2} p={drawn} blocked={i === blocked ? stop : 0} packet={i < (blocked >= 0 ? blocked : n) ? packet : undefined} />;
        })}
      </svg>
      {items.map((it, i) => {
        const p = pos(i);
        return (
          <div key={i} style={{ position: "absolute", left: p.x, top: p.y }}>
            <ItemCard item={it} w={w} h={h} s={pop(f, at[i], fps)} draw={drawP(f, at[i] + 2, 16)} horizontal={vertical} dead={i === blocked ? stop : 0} highlight={i === n - 1 && blocked < 0 && f > at[n - 1] + 10} />
          </div>
        );
      })}
    </>
  );
};

/** Layers that drop in from the top and stack bottom up: chips, then models, then the app. */
const Stack: React.FC<{ d: Diagram; at: number[]; f: number; fps: number }> = ({ d, at, f, fps }) => {
  const items = d.items.slice(0, 4);
  const n = items.length;
  const h = Math.min(120, (STAGE.height - 80 - 16 * (n - 1)) / n);
  const w0 = 860;
  return (
    <>
      {items.map((it, i) => {
        const s = pop(f, at[i], fps);
        const w = w0 - (n - 1 - i) * 0 - i * 60;
        const y = STAGE.height - 10 - (i + 1) * h - i * 16;
        return (
          <div key={i} style={{ position: "absolute", left: (STAGE.width - w) / 2, top: y - (1 - s) * 140, opacity: Math.min(1, s * 1.5) }}>
            <ItemCard item={it} w={w} h={h} s={1} draw={drawP(f, at[i] + 3, 16)} horizontal highlight={i === n - 1} />
          </div>
        );
      })}
    </>
  );
};

const numberIn = (v?: string): number => {
  if (!v) return NaN;
  const m = v.replace(/,/g, "").match(/(\d+(?:\.\d+)?)(?!.*\d)/);
  if (!m) return NaN;
  let n = parseFloat(m[1]);
  if (/billion|\bB\b|bn/i.test(v)) n *= 1000;
  return n;
};

/** Two or three bars on one baseline, the last one green. Heights follow the spoken values on one scale (times as
 * times, so "2-3 days" draws shorter than "weeks"; log scale past 8x); values that aren't figures draw level. */
const Compare: React.FC<{ d: Diagram; at: number[]; f: number; fps: number }> = ({ d, at, f, fps }) => {
  const items = d.items.slice(0, 3);
  const n = items.length;
  const { INK, GREEN, CARD, CSHADOW, dark, EDGE } = usePalette();
  const rel = barHeights(items.map((it) => it.value));
  const base = STAGE.height - 150;
  const maxH = base - 150;  // room for the figure over the tallest bar, below the caption ("WEEKS" sat on it at -100)
  const colW = Math.min(260, (STAGE.width - 80) / n - 60);
  const slot = STAGE.width / n;
  return (
    <>
      <svg width={STAGE.width} height={STAGE.height} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
        <line x1={0} y1={base} x2={STAGE.width} y2={base} stroke={EDGE} strokeWidth={5} pathLength={1} strokeDasharray={1} strokeDashoffset={1 - drawP(f, 0, 12)} />
      </svg>
      {items.map((it, i) => {
        const grow = interpolate(f, [at[i], at[i] + 0.7 * fps], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
        const hh = maxH * rel[i] * grow;
        const x = slot * i + (slot - colW) / 2;
        const last = i === n - 1;
        const label = it.label.toUpperCase();
        return (
          <React.Fragment key={i}>
            <div style={{ position: "absolute", left: x, top: base - hh, width: colW, height: hh, background: last ? GREEN : CARD, border: dark ? "none" : `4px solid ${INK}`, borderBottom: "none", boxShadow: dark ? CSHADOW.replace(/^12px 12px/, "12px 0") : `8px 0 0 ${INK}`,
              backgroundImage: last ? undefined : "repeating-linear-gradient(135deg, rgba(18,18,18,0.18) 0 3px, transparent 3px 14px)" }} />
            <div style={{ position: "absolute", left: x - 30, width: colW + 60, top: base - hh - 84, textAlign: "center", opacity: grow, fontFamily: FONT, fontWeight: 900, fontSize: (it.value || "").length > 7 ? 54 : 70, letterSpacing: -2, color: INK }}>{it.value || ""}</div>
            <div style={{ position: "absolute", left: slot * i, width: slot, top: base + 18, display: "flex", flexDirection: "column", alignItems: "center", gap: 8, opacity: pop(f, at[i], fps) }}>
              <Icon name={it.icon} size={64} p={drawP(f, at[i], 14)} />
              <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: label.length > 12 ? 26 : 32, color: INK, textAlign: "center", lineHeight: 1 }}>{label}</div>
            </div>
          </React.Fragment>
        );
      })}
    </>
  );
};

/** Rows that tick off as the narrator names them. */
const Checklist: React.FC<{ d: Diagram; at: number[]; f: number; fps: number }> = ({ d, at, f, fps }) => {
  const items = d.items.slice(0, 4);
  const n = items.length;
  // Bigger rows, centred on the stage: two or three short rows at the top left most of the page bare.
  const { INK, GREEN, RED, CARD, CINK, CGREEN, RULE, dark } = usePalette();
  const rowH = Math.min(165, (STAGE.height - 70) / n);
  const top0 = 70 + Math.max(0, (STAGE.height - 70 - n * rowH) / 2 - 40);
  return (
    <>
      {items.map((it, i) => {
        const s = pop(f, at[i], fps);
        const tick = drawP(f, at[i] + 8, 9);
        const label = it.label.toUpperCase();
        return (
          <div key={i} style={{ position: "absolute", left: 20, right: 20, top: top0 + i * rowH, height: rowH - 20, display: "flex", alignItems: "center", gap: 30, opacity: Math.min(1, s * 1.4), transform: `translateX(${(1 - s) * -50}px)`, borderBottom: i < n - 1 ? `3px dashed ${RULE}` : "none" }}>
            <svg width={92} height={92} viewBox="0 0 78 78" style={{ flexShrink: 0 }}>
              <rect x={5} y={5} width={68} height={68} rx={12} fill={CARD} stroke={dark ? CARD : INK} strokeWidth={5} />
              {/* An alert row ("Valuation: not given") gets a dash, not a tick: a tick reads as confirmed. */}
              {it.icon === "alert" ? (
                <path d="M21 39H57" fill="none" stroke={RED} strokeWidth={10} strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - tick} />
              ) : (
                <path d="M19 40L33 53L60 24" fill="none" stroke={dark ? CGREEN : GREEN} strokeWidth={10} strokeLinecap="round" strokeLinejoin="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - tick} />
              )}
            </svg>
            <Icon name={it.icon} size={84} p={drawP(f, at[i] + 2, 14)} />
            <div style={{ flex: 1, minWidth: 0, fontFamily: FONT, fontWeight: 900, fontSize: label.length > 20 ? 44 : 54, lineHeight: 1.02, letterSpacing: -0.8, color: INK }}>{label}</div>
            {it.value ? <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 32, color: it.icon === "alert" ? RED : GREEN }}>{it.value.toUpperCase()}</div> : null}
          </div>
        );
      })}
    </>
  );
};

/** One big figure the narrator says ("100 to 400 times"), counting up beside its icon, with a filling gauge. */
const Meter: React.FC<{ d: Diagram; at: number[]; f: number; fps: number }> = ({ d, at, f, fps }) => {
  const it = d.items[0];
  const other = d.items[1];
  const { INK, GREEN, CARD, CINK, CGREEN, CBORDER, CSHADOW, FADED, dark } = usePalette();
  const value = (it.value || it.label).toUpperCase();
  const target = numberIn(it.value);
  const grow = interpolate(f, [at[0], at[0] + 0.9 * fps], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  // No count: a paused frame mid count read "UNDER 89 MS" (same fault Santi saw on the amount). The bar fills instead.
  void target;
  const shown = value;
  // Fit the figure beside its 190px icon: "THOUSANDS" at 136px ran off the right edge (breakdown test, Dec 14).
  const size = Math.min(180, Math.floor((STAGE.width - 190 - 34 - 10) / Math.max(1, shown.length * 0.64)));
  return (
    <>
      <div style={{ position: "absolute", left: 0, right: 0, top: 70, display: "flex", alignItems: "center", gap: 34, opacity: pop(f, at[0], fps) }}>
        <div style={{ width: 190, height: 190, flexShrink: 0, background: CARD, border: CBORDER, borderRadius: 26, boxShadow: CSHADOW, display: "flex", alignItems: "center", justifyContent: "center" }}>
          <Icon name={it.icon} size={130} p={drawP(f, at[0] + 2, 16)} color={CINK} accent={CGREEN} />
        </div>
        <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: size, lineHeight: 0.92, letterSpacing: -size * 0.04, color: INK, fontVariantNumeric: "tabular-nums", whiteSpace: "nowrap" }}>{shown}</div>
      </div>
      <div style={{ position: "absolute", left: 0, right: 0, top: 310, fontFamily: FONT, fontWeight: 900, fontSize: 44, lineHeight: 1.05, color: INK, opacity: pop(f, at[0] + 6, fps) }}>{it.label.toUpperCase()}</div>
      <div style={{ position: "absolute", left: 0, right: 0, top: 410, height: 44, border: dark ? `4px solid ${CARD}` : `4px solid ${INK}`, borderRadius: 10, background: CARD, overflow: "hidden" }}>
        <div style={{ width: `${grow * 100}%`, height: "100%", background: GREEN, backgroundImage: "repeating-linear-gradient(90deg, transparent 0 46px, rgba(18,18,18,0.35) 46px 50px)" }} />
      </div>
      {other ? (
        <div style={{ position: "absolute", left: 0, right: 0, top: 490, display: "flex", alignItems: "center", gap: 18, opacity: pop(f, at[1] ?? at[0] + 20, fps), fontFamily: MONO, fontWeight: 800, fontSize: 30, letterSpacing: 1.5, color: FADED }}>
          <Icon name={other.icon} size={54} p={drawP(f, (at[1] ?? at[0] + 20) + 2, 14)} color={FADED} accent={FADED} />
          VS {other.label.toUpperCase()}{other.value ? ` · ${other.value.toUpperCase()}` : ""}
        </div>
      ) : null}
    </>
  );
};

/** A photo taped onto the paper, for an explanation sentence the diagram planner left to a picture. */
const TapedPhoto: React.FC<{ beat: Beat; f: number; dur: number }> = ({ beat, f, dur }) => {
  const { fps } = useVideoConfig();
  const { CARD, CINK, TAPE, dark, INK } = usePalette();
  const s = pop(f, 0, fps);
  const t = f / Math.max(1, dur);
  const ratio = beat.w && beat.h ? beat.w / beat.h : 1.5;
  const maxW = 820;
  const maxH = 470;
  const w = Math.min(maxW, maxH * ratio);
  const h = w / ratio;
  const media: React.CSSProperties = { width: "100%", height: "100%", objectFit: "cover", transform: `scale(${1.04 + 0.06 * t})` };
  const label = (beat.label || "").toUpperCase();
  const credit = /wikimedia commons/i.test(beat.credit || "")
    ? (beat.credit || "").replace(/^(photo|video):\s*/i, "").replace(/,?\s*Wikimedia Commons$/i, " · WIKIMEDIA COMMONS").toUpperCase()
    : "";
  return (
    <div style={{ position: "absolute", left: (STAGE.width - w) / 2 - 14, top: 60, opacity: Math.min(1, s * 1.4), transform: `rotate(${-2 + (1 - s) * -6}deg) scale(${0.9 + 0.1 * s})` }}>
      <div style={{ background: CARD, padding: 14, paddingBottom: 18, boxShadow: dark ? "12px 14px 0 #0C110B" : "10px 12px 0 rgba(18,18,18,0.85)", border: dark ? "none" : `3px solid ${INK}` }}>
        <div style={{ width: w, height: h, overflow: "hidden", background: "#DDD" }}>
          {beat.video ? <OffthreadVideo src={staticFile(beat.video)} muted style={media} /> : beat.image ? <Img src={staticFile(beat.image)} style={media} /> : null}
        </div>
        {label ? <div style={{ marginTop: 12, fontFamily: MONO, fontWeight: 800, fontSize: 24, letterSpacing: 1.5, color: CINK }}>{label}</div> : null}
        {/* An archive photo carries its author and licence (CC BY and CC BY-SA require it), set small under the label. */}
        {credit ? <div style={{ marginTop: 6, width: w, fontFamily: MONO, fontWeight: 600, fontSize: 15, letterSpacing: 0.6, color: CINK, opacity: 0.6, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{credit}</div> : null}
      </div>
      <div style={{ position: "absolute", left: -26, top: -14, width: 130, height: 40, background: TAPE, transform: "rotate(-24deg)" }} />
      <div style={{ position: "absolute", right: -26, top: -14, width: 130, height: 40, background: TAPE, transform: "rotate(22deg)" }} />
    </div>
  );
};

/**
 * One shot of the deal scene's stage: a diagram drawn in ink, or a taped photo. It slides in from the right as its
 * sentence starts and out to the left as the next takes over, so the page itself never leaves the screen.
 */
/**
 * A spoken line set in big ink on the page, each word darkening as it is said: for a take sentence that asks or turns
 * the story ("So why does a safety lab need GPUs?"), so the page never sits empty between drawings.
 */
const Quote: React.FC<{ beat: Beat; words: Word[]; f: number; fps: number }> = ({ beat, words, f, fps }) => {
  const { INK, GREEN, SHADE } = usePalette();
  const text = (beat.text || "").trim();
  const toks = text.split(/\s+/).filter(Boolean);
  const inBeat = words.filter((w) => w.start >= beat.from - 0.05 && w.start < beat.to);
  const t = beat.from + f / fps;
  const size = text.length > 70 ? 70 : text.length > 45 ? 82 : 96;
  const ask = /\?$/.test(text);
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: 70, bottom: 0, display: "flex", flexDirection: "column", justifyContent: "center" }}>
      {ask && <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 150, lineHeight: 0.8, color: GREEN, WebkitTextStroke: `4px ${SHADE}` }}>?</div>}
      <div style={{ marginTop: ask ? 24 : 0, fontFamily: FONT, fontWeight: 900, fontSize: size, lineHeight: 1.04, letterSpacing: -2, color: INK }}>
        {toks.map((w, i) => {
          const said = inBeat[i] ? t >= inBeat[i].start - 0.05 : f >= (i / Math.max(1, toks.length)) * (beat.to - beat.from) * fps * 0.8;
          return (
            <span key={i} style={{ opacity: said ? 1 : 0.18 }}>
              {w}{i < toks.length - 1 ? " " : ""}
            </span>
          );
        })}
      </div>
    </div>
  );
};

export const StageShot: React.FC<{ beat: Beat; words: Word[]; prev?: Beat; next?: Beat }> = ({ beat, words, next }) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const { INK, GREEN, SHADE } = usePalette();
  const enter = interpolate(f, [0, 10], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const leave = next ? interpolate(f, [durationInFrames - 7, durationInFrames], [0, 1], { ...clamp, easing: Easing.in(Easing.cubic) }) : interpolate(f, [durationInFrames - 8, durationInFrames], [0, 0.4], clamp);
  const x = (1 - enter) * 120 - leave * 160;
  const o = Math.min(enter * 1.4, 1 - leave);
  const d = beat.diagram;
  const title = (d?.title || "").toUpperCase();
  let body: React.ReactNode = null;
  if (beat.kind === "diagram" && d && d.items?.length) {
    const at = itemTimes(d.items, words, beat.from, beat.to, fps);
    const props = { d, at, f, fps };
    body = d.kind === "stack" ? <Stack {...props} /> : d.kind === "compare" ? <Compare {...props} /> : d.kind === "checklist" ? <Checklist {...props} /> : d.kind === "meter" ? <Meter {...props} /> : <Flow {...props} dur={durationInFrames} />;
  } else if (beat.kind === "image" && hasMedia(beat)) {
    body = <TapedPhoto beat={beat} f={f} dur={durationInFrames} />;
  } else if (beat.kind === "quote" && beat.text) {
    body = <Quote beat={beat} words={words} f={f} fps={fps} />;
  }
  if (!body) return null;
  return (
    <div style={{ position: "absolute", left: STAGE.left, top: STAGE.top, width: STAGE.width, height: STAGE.height, opacity: o, transform: `translateX(${x}px)` }}>
      {title && beat.kind === "diagram" ? (
        <div style={{ position: "absolute", left: 0, top: 0, display: "flex", alignItems: "center", gap: 14, fontFamily: MONO, fontWeight: 800, fontSize: 26, letterSpacing: 3, color: INK }}>
          <div style={{ width: 14, height: 14, background: GREEN, border: `3px solid ${SHADE}` }} />
          {title}
        </div>
      ) : null}
      {body}
    </div>
  );
};
