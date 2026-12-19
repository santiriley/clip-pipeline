import React from "react";
import { Easing, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { displayDate } from "../dates";
import { FONT, MONO, SERIF } from "../theme";
import { Beat, Episode, Word } from "../types";
import { CLASSIC, useLook } from "../look";
import { STAGE, StageShot } from "./Diagram";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
/** The paper backdrop: warm off-white with a faint blueprint grid and darker edges (Scaled Thinking's white scenes).
 * The look picks it (look.tsx); the pastel look's page is its dark green field. */
export const paperBackdrop: React.CSSProperties = CLASSIC.page;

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

export const Stamp: React.FC<{ lines: string[]; at: number; angle?: number; color?: string }> = ({ lines, at, angle = -9, color: colorProp }) => {
  const f = useCurrentFrame();
  const L = useLook();
  const color = colorProp ?? L.red;
  if (f < at) return null;
  const drop = interpolate(f, [at, at + 6], [2.4, 0.97], { ...clamp, easing: Easing.in(Easing.quad) });
  const settle = interpolate(f, [at + 6, at + 10], [0.97, 1], clamp);
  const s = f < at + 6 ? drop : settle;
  const o = interpolate(f, [at, at + 4], [0, 0.92], clamp);
  const longest = Math.max(...lines.map((l) => l.length));
  const size = longest > 16 ? 52 : longest > 11 ? 62 : 72;
  return (
    <div style={{ transform: `rotate(${angle}deg) scale(${s})`, opacity: o, transformOrigin: "50% 50%" }}>
      {L.darkPage ? null : <InkFilter id="capmap-ink" seed={11} />}
      {/* Pastel: a flat clay sticker with a hard shadow; the ink texture reads as noise on the dark page. */}
      <div style={L.darkPage
        ? { background: color, boxShadow: L.cardShadow, borderRadius: 14, padding: "14px 30px", color: L.cardBg, fontFamily: FONT, fontWeight: 900, fontSize: size * 0.82, lineHeight: 1.04, letterSpacing: 2, textAlign: "center", textTransform: "uppercase" }
        : { filter: "url(#capmap-ink)", border: `8px solid ${color}`, outline: `3px solid ${color}`, outlineOffset: 8, borderRadius: 10, padding: "14px 30px", color, fontFamily: FONT, fontWeight: 900, fontSize: size, lineHeight: 1.04, letterSpacing: 2, textAlign: "center", textTransform: "uppercase" }}>
        {lines.map((l, i) => (
          <div key={i} style={{ fontSize: (i === 0 && lines.length > 1 ? size * 0.52 : size) * (L.darkPage ? 0.82 : 1), letterSpacing: i === 0 && lines.length > 1 ? 8 : 2 }}>{l}</div>
        ))}
      </div>
    </div>
  );
};

/** One receipt line: label, dotted leader, value. */
const Line: React.FC<{ label: string; value: string; s: number; strong?: boolean }> = ({ label, value, s, strong }) => {
  const L = useLook();
  return (
  <div style={{ opacity: s, transform: `translateX(${(1 - s) * -30}px)`, display: "flex", alignItems: "baseline", gap: 14, fontFamily: MONO, fontSize: 30, color: L.ink, marginTop: 18 }}>
    <div style={{ fontWeight: 700, letterSpacing: 2, color: L.faded, flexShrink: 0 }}>{label}</div>
    <div style={{ flex: 1, borderBottom: `3px dotted ${L.rule}`, transform: "translateY(-6px)", minWidth: 30 }} />
    <div style={{ fontFamily: FONT, fontWeight: strong ? 900 : 800, fontSize: value.length > 30 ? 30 : value.length > 20 ? 36 : 42, maxWidth: 660, textAlign: "right", whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{value}</div>
  </div>
  );
};

/**
 * The deal scene, all on paper (Santi, Dec 11: the beige is the stage for what the company does, and it stays up).
 * Top: the receipt, kept to who and how much (logo and name, the amount counting up, the raise against the
 * valuation, and the red stamp naming the lead). Below it, the stage: each explanation sentence gets a diagram drawn
 * in ink (chips, models, agents, the product) or a taped photo, timed to the words. With no shots (a silent check or a
 * failed b-roll step) the stage shows the receipt lines instead, so the page is never half empty.
 * Every figure comes from the episode's sourced fields.
 */
export const DealPaper: React.FC<{ ep: Episode; words?: Word[]; shots?: Beat[]; settled?: boolean; continues?: boolean }> = ({ ep, words = [], shots = [], settled = false, continues = false }) => {
  // settled: the same page carried on into the take, so the receipt is already down (no pop, no stamp, no lines).
  // continues: the page goes on into the next scene, so it neither fades nor leaves its last drawing to fade.
  const fr = useCurrentFrame();
  const L = useLook();
  const INK = L.ink;
  const FADED = L.faded;
  const f = settled ? fr + 30 * 30 : fr;
  const { fps, durationInFrames } = useVideoConfig();
  const cur = /^[€£]/.test(ep.deal.amount) ? ep.deal.amount[0] : "$";
  const parsed = toMillions(ep.deal.amount);
  const v = ep.deal.amountValue || (Number.isFinite(parsed) ? parsed : 0);
  const noAmount = v < 0.95;
  // No count-up: the page opens over the map, so a count runs while half covered and a paused frame read "$42
  // MILLION" (Santi, Dec 11). The real figure lands with a small pop instead.
  const billions = v >= 1000;
  const digits = billions ? (v / 1000).toFixed(v % 1000 ? 1 : 0) : `${v}`;
  const numPop = spring({ frame: f - 6, fps, config: { damping: 13, stiffness: 190 } });
  const finalDigits = billions ? (v / 1000).toFixed(v % 1000 ? 1 : 0) : `${v}`;
  const numSize = Math.min(190, 470 / Math.max(1, finalDigits.length * 0.62));
  const valM = ep.deal.valuation ? toMillions(ep.deal.valuation) : NaN;
  const ladder = !noAmount && Number.isFinite(valM) && valM > v;
  const fill = ladder ? Math.max(0.03, Math.min(1, v / valM)) : 0;
  const grow = interpolate(f, [0.5 * fps, 1.3 * fps], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });

  const leads = ep.investors.filter((i) => i.lead).map((i) => i.name);
  const others = ep.investors.filter((i) => !i.lead).map((i) => i.name);
  const pop = (d: number) => spring({ frame: f - d, fps, config: { damping: 16, stiffness: 150 } });
  const stampAt = settled ? -60 : Math.round(Math.min(1.5 * fps, Math.max(8, durationInFrames - 1.4 * fps)));
  const kick = settled ? 0 : stampKick(fr, stampAt);
  const out = settled || continues ? 1 : interpolate(fr, [durationInFrames - 8, durationInFrames], [1, 0], clamp);
  const enter = pop(0);

  // The Breakdown (a talk, not a round): the page is the talk's card. Header, big line and stamp name the format,
  // never "NO ROUND" or "LED BY" (the channel is the source, not an investor).
  const isBreakdown = ep.format === "breakdown";
  const breakdownLines: { label: string; value: string; strong?: boolean }[] = [
    { label: "FROM", value: ep.deal.round },
    { label: "SPEAKER", value: ep.company.name },
  ];
  const lines: { label: string; value: string; strong?: boolean }[] = isBreakdown ? breakdownLines : [
    { label: "ROUND", value: ep.deal.round },
    ...(noAmount ? [] : [{ label: "RAISED", value: ep.deal.amount, strong: true }]),
    ...(ep.deal.valuation ? [{ label: "VALUED AT", value: ep.deal.valuation }] : []),
    ...(leads.length ? [{ label: leads.length > 1 ? "LED BY" : "LEAD", value: leads.join(", ") }] : []),
    ...(others.length ? [{ label: "WITH", value: others.slice(0, 3).join(", ") + (others.length > 3 ? ` +${others.length - 3}` : "") }] : []),
  ];
  const short = (n: string) => (n.replace(/ \(.*\)$/, "").length > 14 ? n.split(" ")[0] : n.replace(/ \(.*\)$/, ""));
  // No lead: the round is already printed beside the amount, so a stamp would only repeat it on top of that label
  // (Edgerun, Dec 13: "PRE-SEED TOTAL" stamped over "MILLION / PRE-SEED TOTAL"). With no amount it stamps the round.
  const stampLines = isBreakdown ? ["THE", "BREAKDOWN"] : leads.length ? [leads.length > 1 ? "CO-LED BY" : "LED BY", short(leads[0])] : noAmount ? [ep.deal.round] : [];
  const stage = shots.filter((b) => b.kind === "diagram" || (b.kind === "quote" && b.text) || (b.kind === "image" && (b.image || b.video)));
  const firstStage = stage.length ? Math.round(stage[0].from * fps) : 1e6; // interpolate refuses Infinity
  // Receipt lines fill the stage until the first diagram, and for the whole scene when there is none.
  const linesOut = settled ? 0 : interpolate(fr, [firstStage - 8, firstStage], [1, 0], clamp);

  return (
    <div style={{ position: "absolute", inset: 0, opacity: out, transform: `translate(${kick * 9}px, ${kick * -6}px)` }}>
      <div style={{ position: "absolute", left: 70, right: 70, top: 150, opacity: enter, transform: `translateY(${(1 - enter) * 60}px)`, color: INK }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontFamily: MONO, fontWeight: 800, fontSize: 22, letterSpacing: 3, color: FADED }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <div style={{ width: 12, height: 12, borderRadius: 6, background: L.money }} />
            {isBreakdown ? "TALK NOTES" : "DEAL RECEIPT"}
          </div>
          <div>{displayDate(ep.source.published) || ep.date}</div>
        </div>
        <div style={{ marginTop: 12, height: 4, background: INK }} />

        <div style={{ marginTop: 24, display: "flex", alignItems: "center", gap: 24 }}>
          <div style={{ width: 104, height: 104, borderRadius: 22, background: L.darkPage ? L.cardBg : "#FFFFFF", color: L.cardInk, border: L.darkPage ? "none" : `3px solid ${INK}`, display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0, overflow: "hidden", boxShadow: L.darkPage ? L.cardShadow : "7px 7px 0 rgba(18,18,18,0.9)" }}>
            {ep.company.logo ? (
              <Img src={staticFile(ep.company.logo)} style={{ width: 80, height: 80, objectFit: "contain" }} onError={(e) => { (e.currentTarget as HTMLImageElement).style.visibility = "hidden"; }} />
            ) : (
              <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 44 }}>{ep.company.name.replace(/[^A-Za-z0-9]/g, "").slice(0, 2).toUpperCase()}</div>
            )}
          </div>
          <div style={{ minWidth: 0 }}>
            <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: ep.company.name.length > 16 ? 52 : 62, lineHeight: 1, letterSpacing: -1.5 }}>{ep.company.name}</div>
            <div style={{ marginTop: 6, fontFamily: SERIF, fontWeight: 500, fontStyle: "italic", fontSize: 28, lineHeight: 1.2, color: FADED, display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" }}>{ep.company.what}</div>
          </div>
        </div>

        {noAmount ? (
          <div style={{ marginTop: 26, fontFamily: FONT, fontWeight: 900, fontSize: isBreakdown ? 104 : 110, lineHeight: 1, letterSpacing: -4, whiteSpace: "nowrap" }}>{isBreakdown ? "3 TAKEAWAYS" : ep.deal.round}</div>
        ) : (
          <div style={{ marginTop: 18, display: "flex", alignItems: "flex-end", gap: 20 }}>
            <div style={{ display: "flex", alignItems: "flex-start", transform: `scale(${1.06 - 0.06 * numPop})`, transformOrigin: "left bottom" }}>
              <div style={{ fontFamily: FONT, fontWeight: 800, fontSize: numSize * 0.42, lineHeight: 1, marginTop: numSize * 0.1 }}>{cur}</div>
              <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: numSize, lineHeight: 0.9, letterSpacing: -numSize * 0.045, fontVariantNumeric: "tabular-nums" }}>{digits}</div>
            </div>
            <div style={{ paddingBottom: numSize * 0.08 }}>
              <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 32, letterSpacing: 4 }}>{billions ? "BILLION" : "MILLION"}</div>
              <div style={{ marginTop: 8, display: "inline-block", fontFamily: MONO, fontWeight: 800, fontSize: 22, letterSpacing: 2, color: L.darkPage ? L.cardInk : "#FFFFFF", background: L.darkPage ? L.lead : INK, borderRadius: 6, padding: "4px 12px" }}>{ep.deal.round.toUpperCase()}</div>
            </div>
          </div>
        )}

        {ladder && (
          <div style={{ marginTop: 22, opacity: interpolate(f, [0.4 * fps, 0.4 * fps + 6], [0, 1], clamp) }}>
            <div style={{ position: "relative", height: 40 }}>
              {Array.from({ length: 41 }, (_, k) => (
                <div key={k} style={{ position: "absolute", left: `${(k / 40) * 100}%`, bottom: 0, width: 3, height: k % 10 === 0 ? 30 : k % 5 === 0 ? 20 : 12, background: k / 40 <= fill * grow ? L.fillGreen : L.rule }} />
              ))}
              <div style={{ position: "absolute", left: 0, bottom: -8, height: 6, width: `${fill * grow * 100}%`, background: L.fillGreen }} />
            </div>
            <div style={{ marginTop: 16, display: "flex", justifyContent: "space-between", fontFamily: MONO, fontWeight: 800, fontSize: 25, letterSpacing: 1.5 }}>
              <div style={{ color: L.pageGreen }}>{ep.deal.amount} RAISED</div>
              <div style={{ color: INK }}>VALUED AT {ep.deal.valuation}</div>
            </div>
          </div>
        )}

        <div style={{ marginTop: 22, height: 3, background: INK }} />
      </div>

      {linesOut > 0 && (
        <div style={{ position: "absolute", left: 70, right: 70, top: STAGE.top + 10, opacity: linesOut, color: INK }}>
          {lines.map((l, i) => (
            <Line key={l.label} {...l} s={pop(14 + i * 5)} />
          ))}
          <div style={{ marginTop: 26, fontFamily: MONO, fontSize: 18, letterSpacing: 1.5, color: FADED, opacity: pop(36) }}>
            SOURCE: {ep.source.name.replace(/ \(.*\)$/, "").toUpperCase()} · FIGURES AS REPORTED
          </div>
        </div>
      )}

      {stage.map((b, k) => {
        const a = Math.round(b.from * fps);
        const isLast = k === stage.length - 1;
        const z = isLast ? durationInFrames : Math.round(stage[k + 1].from * fps);
        const nextB = stage[k + 1] ?? (continues ? b : undefined);
        return (
          <Sequence key={k} from={a} durationInFrames={Math.max(1, z - a)} layout="none">
            <StageShot beat={b} words={words} prev={stage[k - 1]} next={nextB} />
          </Sequence>
        );
      })}

      {/* With no amount the round ("YC X26") is set huge on that line, so the stamp sits below it, not over it. */}
      {stampLines.length > 0 && (
        <div style={{ position: "absolute", right: 80, top: noAmount ? 490 : 360, pointerEvents: "none" }}>
          <Stamp lines={stampLines} at={stampAt} />
        </div>
      )}
    </div>
  );
};
