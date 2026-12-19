import React from "react";
import { Easing, Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { C, FONT, FPS, MONO } from "../theme";
import { hookCardAt } from "../timing";
import { Episode, Word } from "../types";
import { HeadlineCard, MediaInset } from "./SourceCard";
import { useLook } from "../look";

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
      {withImage && <MediaInset ep={ep} top={1040} delay={Math.max(cardAt + 12, Math.round(3.6 * FPS))} />}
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
  const L = useLook();
  const [amt, ...rest] = text.split(" · ");
  return (
    <div style={{ marginTop: 18, opacity, background: L.money, color: L.chipInk, fontFamily: FONT, fontWeight: 900, borderRadius: 14,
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
  const L = useLook();
  const o = interpolate(f, [cardAt - 6, cardAt + 4], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: 1040, display: "flex", justifyContent: "center", opacity: o }}>
      <div style={{ background: L.money, color: L.chipInk, fontFamily: MONO, fontWeight: 800, fontSize: 34, letterSpacing: 3, padding: "8px 20px", borderRadius: 10 }}>
        {text}
      </div>
    </div>
  );
};

/**
 * The text hook's lines: split on a line break or a sentence period (never the period inside "$1.6M"), stripped of
 * punctuation the hook rules don't allow (quotes, parentheses, $ % & + and the decimal point stay), two lines at most.
 */
export const hookLines = (text: string): string[] =>
  text
    .split(/\n|(?<!\d)\.|\.(?!\d)/)
    .map((s) => s.replace(/[,;:!?\u2014\u2013]/g, " ").replace(/\s+/g, " ").trim())
    .filter(Boolean)
    .slice(0, 2);

/**
 * The text hook. For the first ~3.2s it is a stamp: up to two huge lines at the top, white then green, readable with
 * the sound off. When the proof comes in it shrinks into the small top banner, and at about 4.5s it becomes the key
 * number.
 */
const HookBanner: React.FC<{ text: string; cardAt: number; stake?: string }> = ({ text, cardAt, stake }) => {
  const f = useCurrentFrame();
  const L = useLook();
  const flat = L.name === "pastel";
  const { fps, durationInFrames } = useVideoConfig();
  const clampX = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
  const out = interpolate(f, [durationInFrames - 8, durationInFrames], [1, 0], clampX);
  const lines = hookLines(text);
  const swap = interpolate(f, [Math.max(4.3 * fps, cardAt + 10), Math.max(4.7 * fps, cardAt + 22)], [0, 1], clampX);
  // Stamp size: as big as the longest line allows inside the 900px text width (~0.66em per capital in Inter 900),
  // capped at 120px. A typical 15 to 22 character line lands at 62 to 90px, two to three times the old banner.
  const longest = Math.max(1, ...lines.map((l) => l.length));
  const big = Math.max(52, Math.min(120, 900 / (longest * 0.66)));
  const shrink = interpolate(f, [cardAt - 8, cardAt + 4], [0, 1], { ...clampX, easing: Easing.inOut(Easing.cubic) });
  const size = interpolate(shrink, [0, 1], [big, 40]);
  const enter = spring({ frame: f, fps, config: { damping: 16, stiffness: 180 } });
  const number = stake || "";
  const box = (i: number): React.CSSProperties => ({
    background: i === 1 && shrink < 0.5 ? L.money : L.boxBg, color: L.chipInk, fontFamily: FONT, fontWeight: 900,
    fontSize: size, lineHeight: 1.02, letterSpacing: interpolate(shrink, [0, 1], [-3, -1]),
    padding: `${interpolate(shrink, [0, 1], [14, 10])}px ${interpolate(shrink, [0, 1], [26, 18])}px`, borderRadius: 12,
    boxShadow: flat ? `10px 10px 0 ${L.shade}` : "0 10px 28px rgba(0,0,0,0.45)", alignSelf: shrink < 0.5 ? "center" : "flex-start", maxWidth: 960,
    textAlign: "center",
  });
  return (
    <div style={{ position: "absolute", left: 60, right: 60, top: 140, display: "flex", flexDirection: "column", gap: 12, opacity: out,
      transform: `scale(${0.9 + 0.1 * enter})`, transformOrigin: "top center" }}>
      {/* The lines leave before the number arrives, in the same spot, so two stamps never stack. */}
      {(!number || swap < 0.5) && lines.map((line, i) => <div key={i} style={{ ...box(i), opacity: number ? 1 - swap * 2 : 1 }}>{line}</div>)}
      {number && swap >= 0.5 ? <div style={{ ...box(0), opacity: (swap - 0.5) * 2, background: L.money, fontSize: 64, letterSpacing: -2, transform: `scale(${0.92 + 0.08 * (swap - 0.5) * 2})`, transformOrigin: "left center" }}>{number}</div> : null}
    </div>
  );
};

/** "$30B" or "€1.2 billion" to millions; NaN when the text carries no number. */
const toMillions = (text: string): number => {
  const n = parseFloat(text.replace(/,/g, "").replace(/[^0-9.]/g, ""));
  if (!Number.isFinite(n)) return NaN;
  if (/\d\s*(B|bn|billion)\b/i.test(text)) return n * 1000;
  if (/\d\s*(K|thousand)\b/i.test(text)) return n / 1000;
  return n;
};

/** Dark glass with a faint grid and a green edge glow: the box every company sits in. */
const glass: React.CSSProperties = {
  background: "rgba(7,11,18,0.88)",
  backgroundImage:
    "linear-gradient(rgba(255,255,255,0.035) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.035) 1px, transparent 1px)",
  backgroundSize: "40px 40px",
  border: "1px solid rgba(255,255,255,0.10)",
  borderRadius: 22,
  boxShadow: `0 30px 90px rgba(0,0,0,0.7), 0 0 0 2px rgba(61,220,151,0.55), 0 0 70px rgba(61,220,151,0.22)`,
};

/** Company logo on a white tile, or its initials when the source step found no logo. */
const LogoTile: React.FC<{ name: string; logo?: string; size: number }> = ({ name, logo, size }) => (
  <div style={{ width: size, height: size, borderRadius: size * 0.22, background: "#FFFFFF", display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0, boxShadow: `0 0 30px rgba(61,220,151,0.35)`, overflow: "hidden" }}>
    {logo ? (
      <Img src={staticFile(logo)} style={{ width: size * 0.78, height: size * 0.78, objectFit: "contain" }} />
    ) : (
      <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: size * 0.42, color: "#0A0A0A" }}>{name.replace(/[^A-Za-z0-9]/g, "").slice(0, 2).toUpperCase()}</div>
    )}
  </div>
);

const Chip: React.FC<{ text: string; color: string; tag?: string; s: number }> = ({ text, color, tag, s }) => (
  <div style={{ opacity: s, transform: `translateY(${(1 - s) * 24}px)`, display: "flex", alignItems: "center", gap: 12, background: "rgba(255,255,255,0.06)", border: `1.5px solid ${color}`, borderRadius: 12, padding: "10px 18px" }}>
    <div style={{ width: 12, height: 12, borderRadius: 6, background: color, boxShadow: `0 0 12px ${color}` }} />
    <div style={{ fontFamily: FONT, fontWeight: 800, fontSize: text.length > 22 ? 30 : 36, color: C.text }}>{text}</div>
    {tag && <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 16, color: "#0A0A0A", background: color, borderRadius: 4, padding: "2px 7px", letterSpacing: 1.5 }}>{tag}</div>}
  </div>
);

/**
 * The deal as one designed box, not a column of text: logo tile and name on top, the amount as a giant figure with
 * its unit spelled out under it, a tick ruler from the raise to the valuation when the source gives one, and the
 * investors as chips (gold for leads, blue for the rest). Everything in it comes from the episode's sourced fields.
 */
export const Deal: React.FC<{ ep: Episode }> = ({ ep }) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  // Euro/pound rounds carry amountValue 0 (no sourced USD figure): count up the reported amount in its own currency.
  const cur = /^[€£]/.test(ep.deal.amount) ? ep.deal.amount[0] : "$";
  const parsed = parseFloat(ep.deal.amount.replace(/[^0-9.]/g, "")) * (/B\b/i.test(ep.deal.amount) ? 1000 : /K\b/i.test(ep.deal.amount) ? 0.001 : 1);
  const v = ep.deal.amountValue || (Number.isFinite(parsed) ? parsed : 0);
  const count = interpolate(f, [0, 1.2 * fps], [0, v], { extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });
  const billions = v >= 1000;
  const digits = billions ? (count / 1000).toFixed(count >= v ? (v % 1000 ? 1 : 0) : 1) : `${count >= v ? v : Math.round(count)}`;
  // No sourced amount (the YC explainer): the batch is the headline instead of "$0M".
  const noAmount = v < 0.95;
  const leads = ep.investors.filter((i) => i.lead).map((i) => i.name);
  const others = ep.investors.filter((i) => !i.lead).map((i) => i.name);
  const valM = ep.deal.valuation ? toMillions(ep.deal.valuation) : NaN;
  const ladder = !noAmount && Number.isFinite(valM) && valM > v;
  const span = Math.max(24, Math.min(durationInFrames * 0.5, 14 * fps));

  const enter = pop(f, fps, 0);
  const out = interpolate(f, [durationInFrames - 10, durationInFrames], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const finalDigits = billions ? (v / 1000).toFixed(v % 1000 ? 1 : 0) : `${v}`;
  const numSize = Math.min(250, 720 / Math.max(1, finalDigits.length * 0.62));

  const chips: { text: string; color: string; tag?: string }[] = noAmount
    ? [{ text: ep.company.city.name, color: C.lead, tag: "BASED IN" }]
    : [
        ...(leads.length ? leads : ["Undisclosed"]).slice(0, 2).map((n) => ({ text: n, color: C.lead, tag: "LEAD" })),
        ...others.slice(0, 3).map((n) => ({ text: n, color: C.other })),
      ];
  const fill = ladder ? Math.max(0.04, Math.min(1, v / valM)) : 0;
  const grow = interpolate(f, [0.8 * fps, 2 * fps], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: Easing.out(Easing.cubic) });

  return (
    <div style={{ position: "absolute", left: 60, right: 60, top: 330, opacity: enter * out, transform: `translateY(${(1 - enter) * 80}px) scale(${0.95 + 0.05 * enter})`, ...glass, padding: "34px 40px 38px", color: C.text }}>
      <div style={{ display: "flex", alignItems: "center", gap: 26 }}>
        <LogoTile name={ep.company.name} logo={ep.company.logo} size={124} />
        <div style={{ minWidth: 0, flex: 1 }}>
          <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: ep.company.name.length > 16 ? 52 : 64, lineHeight: 1.02, letterSpacing: -1.5 }}>{ep.company.name}</div>
          <div style={{ marginTop: 8, fontFamily: FONT, fontWeight: 600, fontSize: 28, lineHeight: 1.25, color: C.muted, display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" }}>{ep.company.what}</div>
        </div>
      </div>
      <div style={{ marginTop: 22, display: "flex", alignItems: "center", gap: 12, fontFamily: MONO, fontWeight: 700, fontSize: 20, letterSpacing: 2.5, color: C.muted }}>
        <div style={{ width: 8, height: 8, borderRadius: 4, background: C.money }} />
        {ep.company.city.name.toUpperCase()}
        <div style={{ flex: 1, height: 1, background: "rgba(255,255,255,0.14)", marginLeft: 8 }} />
      </div>

      {noAmount ? (
        <div style={{ marginTop: 26, fontFamily: FONT, fontWeight: 900, fontSize: 120, lineHeight: 1, letterSpacing: -4, color: C.money }}>{ep.deal.round}</div>
      ) : (
        <div style={{ marginTop: 18, display: "flex", alignItems: "flex-end", gap: 26 }}>
          <div style={{ display: "flex", alignItems: "flex-start", color: C.money, textShadow: "0 0 40px rgba(61,220,151,0.35)" }}>
            <div style={{ fontFamily: FONT, fontWeight: 800, fontSize: numSize * 0.42, lineHeight: 1, marginTop: numSize * 0.1 }}>{cur}</div>
            <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: numSize, lineHeight: 0.92, letterSpacing: -numSize * 0.04, fontVariantNumeric: "tabular-nums" }}>{digits}</div>
          </div>
          <div style={{ paddingBottom: numSize * 0.1 }}>
            <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 34, letterSpacing: 4, color: C.text }}>{billions ? "BILLION" : "MILLION"}</div>
            <div style={{ marginTop: 10, display: "inline-block", fontFamily: MONO, fontWeight: 800, fontSize: 24, letterSpacing: 2, color: "#0A0A0A", background: C.money, borderRadius: 6, padding: "4px 12px" }}>{ep.deal.round.toUpperCase()}</div>
          </div>
        </div>
      )}

      {ladder && (
        <div style={{ marginTop: 30, opacity: pop(f, fps, 18) }}>
          <div style={{ position: "relative", height: 46 }}>
            {Array.from({ length: 41 }, (_, k) => (
              <div key={k} style={{ position: "absolute", left: `${(k / 40) * 100}%`, bottom: 0, width: 2, height: k % 10 === 0 ? 30 : k % 5 === 0 ? 20 : 12, background: k / 40 <= fill * grow ? C.money : "rgba(255,255,255,0.22)" }} />
            ))}
            <div style={{ position: "absolute", left: 0, bottom: -6, height: 4, width: `${fill * grow * 100}%`, background: C.money, boxShadow: `0 0 14px ${C.money}` }} />
          </div>
          <div style={{ marginTop: 16, display: "flex", justifyContent: "space-between", fontFamily: MONO, fontWeight: 700, fontSize: 21, letterSpacing: 1.5 }}>
            <div style={{ color: C.money }}>{ep.deal.amount} RAISED</div>
            <div style={{ color: C.text }}>VALUED AT {ep.deal.valuation}</div>
          </div>
        </div>
      )}

      <div style={{ marginTop: 32, display: "flex", flexWrap: "wrap", gap: 14 }}>
        {chips.map((c, i) => (
          <Chip key={i} text={c.text} color={c.color} tag={c.tag} s={pop(f, fps, 24 + (i * span) / Math.max(1, chips.length))} />
        ))}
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
  const C = useLook();
  return (
    <div style={{ position: "absolute", left: 70, right: 70, top: 380, fontFamily: FONT, color: C.text, opacity: s, transform: `translateY(${(1 - s) * 40}px)` }}>
      <div style={{ fontFamily: MONO, fontSize: 30, letterSpacing: 4, color: C.money }}>THE TAKE</div>
      <div style={{ marginTop: 24, fontWeight: 900, fontSize: ep.question ? 66 : 78, lineHeight: 1.08, letterSpacing: -1 }}>{ep.take}</div>
      {ep.question ? (
        <div style={{ marginTop: 48, opacity: q, transform: `scale(${0.92 + 0.08 * q})`, transformOrigin: "left center" }}>
          <div style={{ display: "inline-block", background: C.money, color: C.chipInk, fontWeight: 900, fontSize: 52, lineHeight: 1.1, padding: "14px 26px 18px", borderRadius: 14 }}>
            {ep.question}
          </div>
          <div style={{ marginTop: 18, fontFamily: MONO, fontWeight: 800, fontSize: 34, letterSpacing: 4, color: C.text }}>ANSWER IN THE COMMENTS</div>
        </div>
      ) : (
        <div style={{ marginTop: 60, fontWeight: 700, fontSize: 36, color: C.muted }}>Follow for one deal a day, mapped.</div>
      )}
      <div style={{ marginTop: 18, fontFamily: MONO, fontWeight: 800, fontSize: 28, letterSpacing: 6, color: C.money }}>CAPITAL MAP</div>
      {/* The reason to follow, under the question (the references end on the handle and a promise). */}
      <div style={{ marginTop: 10, fontFamily: MONO, fontWeight: 700, fontSize: 26, letterSpacing: 3, color: C.muted, opacity: q }}>@CAPITALMAPDAILY · ONE DEAL A DAY, MAPPED</div>
    </div>
  );
};
