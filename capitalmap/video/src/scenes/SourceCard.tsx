import React from "react";
import { Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { HighlightLine } from "../HighlightLine";
import { displayDate } from "../dates";
import { C, FONT, MONO, SERIF } from "../theme";
import { Episode, Word } from "../types";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/** In and out with the scene: spring up on entry, fade over the last few frames. */
const useEnter = (delay: number) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const s = spring({ frame: f - delay, fps, config: { damping: 16, stiffness: 120 } });
  const out = interpolate(f, [durationInFrames - 8, durationInFrames], [1, 0], clamp);
  return { s, out };
};

/** How the card body looks for one outlet: the reference reels dress each source's card in that outlet's colours. */
export type OutletStyle = { bg: string; ink: string; serif: boolean; hi: string; foot: string };

const WHITE_SERIF: OutletStyle = { bg: "#FFFFFF", ink: "#111111", serif: true, hi: C.hi, foot: "#8A8A8A" };
const WHITE_SANS: OutletStyle = { ...WHITE_SERIF, serif: false };
const DARK_SANS: OutletStyle = { bg: "#11151C", ink: "#F2F6FB", serif: false, hi: "rgba(61,220,151,0.42)", foot: "#7D8794" };

export const outletStyle = (name: string): OutletStyle => {
  const n = name.toLowerCase();
  if (/financial times|\bft\b/.test(n)) return { bg: "#FFF1E5", ink: "#33302E", serif: true, hi: C.hi, foot: "#8C7E72" };
  if (/youtube/.test(n)) return { ...DARK_SANS, bg: "#0F0F0F" };
  if (/bloomberg/.test(n)) return { ...DARK_SANS, bg: "#000000" };
  if (/cnbc/.test(n)) return { ...DARK_SANS, bg: "#0B1D3A" };
  if (/sifted|pitchbook|crunchbase|the information|axios pro|venturebeat/.test(n)) return DARK_SANS;
  if (/techcrunch|reuters|axios|insider|verge|wired|semafor/.test(n)) return WHITE_SANS;
  return WHITE_SERIF;
};

/** The outlet's own logo in a white circle, or its first two letters when the source step found none. */
export const OutletMark: React.FC<{ name: string; logo?: string; size?: number }> = ({ name, logo, size = 40 }) =>
  logo ? (
    <Img src={staticFile(logo)} style={{ width: size, height: size, borderRadius: size / 2, objectFit: "cover", background: "#FFFFFF", flexShrink: 0 }} />
  ) : (
    <div style={{ width: size, height: size, borderRadius: size / 2, background: "#FFFFFF", color: "#0A0A0A", fontFamily: FONT, fontWeight: 900, fontSize: size * 0.5, display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
      {name.slice(0, 2).toUpperCase()}
    </div>
  );

/** Black outlet header shared by every source card: logo circle, outlet name, mono date. */
export const OutletHeader: React.FC<{ name: string; logo?: string; published?: string; pad?: string }> = ({ name, logo, published, pad = "14px 22px" }) => (
  <div style={{ background: "#0A0A0A", padding: pad, display: "flex", alignItems: "center", justifyContent: "space-between", gap: 16 }}>
    <div style={{ display: "flex", alignItems: "center", gap: 14, minWidth: 0 }}>
      <OutletMark name={name} logo={logo} />
      <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 28, color: "#FFFFFF", letterSpacing: 0.5, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
        {name.replace(/ \(.*\)$/, "").toUpperCase()}
      </div>
    </div>
    <div style={{ fontFamily: MONO, fontWeight: 700, fontSize: 19, color: "#BFBFBF", letterSpacing: 1, whiteSpace: "nowrap" }}>{displayDate(published)}</div>
  </div>
);

/**
 * The source article rebuilt as a card: outlet header, the headline exactly as published, and a highlight that
 * sweeps across it in step with the narration. Rebuilt rather than screenshotted so it is always clean and legible.
 */
export const HeadlineCard: React.FC<{ ep: Episode; words: Word[]; top: number; delay?: number }> = ({ ep, words, top, delay = 6 }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const { s, out } = useEnter(delay);
  const src = ep.source;
  const title = src.title || ep.headline;
  const st = outletStyle(src.name);
  const t = f / fps;
  // Spoken words drive the fill. With no timings, nothing is marked (same as before).
  const frac = 0;
  const size = title.length > 90 ? 44 : title.length > 60 ? 50 : 54;

  return (
    <div
      style={{
        position: "absolute",
        left: 60,
        right: 60,
        top,
        opacity: s * out,
        transform: `translateY(${(1 - s) * 70}px) scale(${0.96 + 0.04 * s})`,
        boxShadow: "0 30px 80px rgba(0,0,0,0.7)",
        borderRadius: 14,
        overflow: "hidden",
        background: st.bg,
      }}
    >
      <OutletHeader name={src.name} logo={src.logo} published={src.published} />
      <div style={{ padding: "24px 30px 18px" }}>
        <div style={{ fontFamily: st.serif ? SERIF : FONT, fontWeight: st.serif ? 600 : 800, fontSize: size, lineHeight: 1.16, letterSpacing: st.serif ? 0 : -0.5, color: st.ink }}>
          <HighlightLine text={title} words={words} t={t} frac={frac} bridge="14px 0 0" litEnd={0.85} color={st.hi} />
        </div>
        <div style={{ marginTop: 16, fontFamily: MONO, fontSize: 18, color: st.foot, letterSpacing: 0.5 }}>HEADLINE AS PUBLISHED</div>
      </div>
    </div>
  );
};

/**
 * Footage box chrome, shared by the hook inset and the b-roll unit: a black bar with a live dot, the source in bold
 * caps and the kind of shot in mono on the right.
 */
export const FootageBar: React.FC<{ source: string; kind: string; live?: boolean; inset?: boolean }> = ({ source, kind, live, inset }) => (
  <div style={{ padding: inset ? "11px 18px 11px 96px" : "11px 18px", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
    <div style={{ display: "flex", alignItems: "center", gap: 10, fontFamily: FONT, fontWeight: 900, fontSize: 22, color: "#FFFFFF", letterSpacing: 0.5 }}>
      <div style={{ width: 11, height: 11, borderRadius: 6, background: live ? "#FF3B30" : C.key, boxShadow: `0 0 10px ${live ? "#FF3B30" : C.key}` }} />
      <span style={{ maxWidth: 620, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{source.replace(/ \(.*\)$/, "").toUpperCase()}</span>
    </div>
    <div style={{ fontFamily: MONO, fontWeight: 700, fontSize: 16, color: "#9A9A9A", letterSpacing: 2, flexShrink: 0 }}>{kind}</div>
  </div>
);

/** Inside the picture: a subject chip on the lower left, the credit on the right and a thin progress line along the bottom. */
export const FootageChyron: React.FC<{ label: string; credit?: string; progress: number }> = ({ label, credit, progress }) => (
  <>
    <div style={{ position: "absolute", left: 0, right: 0, bottom: 0, height: 120, background: "linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(0,0,0,0.65) 100%)" }} />
    {label && (
      <div style={{ position: "absolute", left: 14, bottom: 20, maxWidth: "68%", background: "#0A0A0A", padding: "6px 12px", fontFamily: MONO, fontWeight: 800, fontSize: 18, color: "#FFFFFF", letterSpacing: 1.5, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
        {label.toUpperCase()}
      </div>
    )}
    {credit && (
      <div style={{ position: "absolute", right: 14, bottom: 24, maxWidth: "28%", fontFamily: MONO, fontSize: 13, color: "rgba(255,255,255,0.7)", letterSpacing: 0.5, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>
        {credit.toUpperCase()}
      </div>
    )}
    <div style={{ position: "absolute", left: 0, bottom: 0, height: 5, width: `${Math.max(0, Math.min(1, progress)) * 100}%`, background: C.key }} />
  </>
);

/** The article's lead image under the footage bar ("● TECHCRUNCH ... PHOTO"), with its subject chip. */
export const MediaInset: React.FC<{ ep: Episode; top: number; delay?: number }> = ({ ep, top, delay = 16 }) => {
  const { s, out } = useEnter(delay);
  const f = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const src = ep.source;
  if (!src.image) return null;
  const label = src.imageLabel || ep.company.name;
  const zoom = 1.02 + f * 0.0009; // slow push-in so the still doesn't feel dead
  const progress = (f - delay) / Math.max(1, durationInFrames - delay);
  return (
    <div
      style={{
        position: "absolute",
        left: 70,
        right: 70,
        top,
        opacity: s * out,
        transform: `translateY(${(1 - s) * 70}px)`,
        boxShadow: "0 30px 80px rgba(0,0,0,0.7)",
        borderRadius: 12,
        overflow: "hidden",
        background: "#0A0A0A",
      }}
    >
      <FootageBar source={src.name} kind="PHOTO" />
      <div style={{ position: "relative", height: 400, overflow: "hidden", margin: "0 8px 8px", borderRadius: 6 }}>
        <Img src={staticFile(src.image)} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoom})` }} />
        <FootageChyron label={label} progress={progress} />
      </div>
    </div>
  );
};
