import React from "react";
import { Img, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { C, FONT, MONO, SERIF } from "../theme";
import { Episode, Word } from "../types";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/** "Dec 3, 2026" -> "3 DEC 2026", the newsroom-card date style. */
const cardDate = (s?: string) => {
  if (!s) return "";
  const m = s.match(/^([A-Za-z]{3})[a-z]*\.? (\d{1,2}), (\d{4})$/);
  return m ? `${m[2]} ${m[1].toUpperCase()} ${m[3]}` : s.toUpperCase();
};

/** In and out with the scene: spring up on entry, fade over the last few frames. */
const useEnter = (delay: number) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const s = spring({ frame: f - delay, fps, config: { damping: 16, stiffness: 120 } });
  const out = interpolate(f, [durationInFrames - 8, durationInFrames], [1, 0], clamp);
  return { s, out };
};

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
  const tw = title.split(/\s+/).filter(Boolean);

  // Highlight progress follows the narration: by the time half the hook is spoken, half the headline is marked.
  const t = f / fps;
  const spoken = words.filter((w) => w.start <= t).length;
  const frac = words.length ? spoken / words.length : 0;
  const lit = Math.round(interpolate(frac, [0.05, 0.85], [0, tw.length], clamp));

  return (
    <div
      style={{
        position: "absolute",
        left: 140,
        right: 140,
        top,
        opacity: s * out,
        transform: `translateY(${(1 - s) * 70}px)`,
        boxShadow: "0 24px 60px rgba(0,0,0,0.6)",
        borderRadius: 14,
        overflow: "hidden",
        background: "#FFFFFF",
      }}
    >
      <div style={{ background: "#0A0A0A", padding: "16px 24px", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          {src.logo ? (
            <Img src={staticFile(src.logo)} style={{ width: 40, height: 40, borderRadius: 20, objectFit: "cover", background: "#FFFFFF" }} />
          ) : (
            <div style={{ width: 40, height: 40, borderRadius: 20, background: "#FFFFFF", color: "#0A0A0A", fontFamily: FONT, fontWeight: 900, fontSize: 22, display: "flex", alignItems: "center", justifyContent: "center" }}>
              {src.name.slice(0, 2).toUpperCase()}
            </div>
          )}
          <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 30, color: "#FFFFFF", letterSpacing: 0.5 }}>{src.name.toUpperCase()}</div>
        </div>
        <div style={{ fontFamily: MONO, fontWeight: 700, fontSize: 20, color: "#D8D8D8", letterSpacing: 1 }}>{cardDate(src.published)}</div>
      </div>
      <div style={{ padding: "24px 30px 18px" }}>
        <div style={{ fontFamily: SERIF, fontWeight: 600, fontSize: 46, lineHeight: 1.18, color: "#111111" }}>
          {tw.map((w, i) => (
            <span
              key={i}
              style={{
                background: i < lit ? C.hi : "transparent",
                boxShadow: i < lit && i + 1 < lit ? `14px 0 0 ${C.hi}` : "none", // closes the gap to the next lit word
                padding: "0 2px",
              }}
            >
              {w}
              {i < tw.length - 1 ? " " : ""}
            </span>
          ))}
        </div>
        <div style={{ marginTop: 16, fontFamily: MONO, fontSize: 18, color: "#8A8A8A" }}>Headline as published · capitalmap card</div>
      </div>
    </div>
  );
};

/** The article's lead image under a black label bar: "● BASETEN · TECHCRUNCH". */
export const MediaInset: React.FC<{ ep: Episode; top: number; delay?: number }> = ({ ep, top, delay = 16 }) => {
  const { s, out } = useEnter(delay);
  const f = useCurrentFrame();
  const src = ep.source;
  if (!src.image) return null;
  const label = (src.imageLabel || ep.company.name).toUpperCase();
  const zoom = 1 + f * 0.0006; // slow push-in so the still doesn't feel dead
  return (
    <div
      style={{
        position: "absolute",
        left: 150,
        right: 150,
        top,
        opacity: s * out,
        transform: `translateY(${(1 - s) * 70}px)`,
        boxShadow: "0 24px 60px rgba(0,0,0,0.6)",
        borderRadius: 12,
        overflow: "hidden",
        background: "#0A0A0A",
      }}
    >
      <div style={{ padding: "12px 20px", display: "flex", alignItems: "center", justifyContent: "space-between", fontFamily: MONO, fontWeight: 800 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12, fontSize: 21, color: "#FFFFFF", letterSpacing: 1 }}>
          <div style={{ width: 11, height: 11, borderRadius: 6, background: C.key }} />
          {label.length > 30 ? label.slice(0, 29) + "…" : label}
        </div>
        <div style={{ fontSize: 16, color: "#9A9A9A", letterSpacing: 1 }}>{src.name.toUpperCase()}</div>
      </div>
      <div style={{ height: 400, overflow: "hidden", margin: "0 8px 8px", borderRadius: 6 }}>
        <Img src={staticFile(src.image)} style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoom})` }} />
      </div>
    </div>
  );
};
