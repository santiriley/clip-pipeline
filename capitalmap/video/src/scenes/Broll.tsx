import React from "react";
import { Easing, Img, OffthreadVideo, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { displayDate } from "../dates";
import { hasMedia } from "../media";
import { HighlightLine } from "../HighlightLine";
import { C, FONT, MONO, SERIF } from "../theme";
import { Beat, Word } from "../types";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
// The same footprint as the hook's headline card + media inset, so the whole video reads as one system.
const UNIT = { left: 195, width: 690, top: 760, media: 400 };

/** One picture or clip filling the media box, always moving: footage plays muted with a gentle push, stills a stronger one. */
export const Media: React.FC<{ beat: Beat; index: number; t: number }> = ({ beat, index, t }) => {
  const push = index % 2 === 0;
  const dir = index % 4 < 2 ? 1 : -1;
  const amt = beat.video ? 0.05 : 0.14;
  const kb = push ? 1.03 + amt * t : 1.03 + amt - amt * t;
  const style: React.CSSProperties = {
    position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover",
    transform: `scale(${kb}) translateX(${dir * (-16 + 32 * t)}px)`,
  };
  if (beat.video) return <OffthreadVideo src={staticFile(beat.video)} muted style={style} />;
  if (!beat.image) return null;
  return <Img src={staticFile(beat.image)} style={style} />;
};

/**
 * motionmedialabs-style unit under the map: a white card with what the narrator is saying (highlighted as it's
 * spoken) and, attached below it, a labeled media box with footage or a picture of exactly that. The unit springs in
 * when a run of shots starts and drops out when it ends; between shots the picture wipes across inside the box and
 * the card's text changes with the sentence.
 */
export const Broll: React.FC<{ beat: Beat; index: number; prev?: Beat; next?: Beat; words: Word[]; source: { name: string; title?: string; published?: string }; headline: string }> = ({ beat, index, prev, next, words, source, headline }) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  if (!hasMedia(beat)) return null;
  const first = !prev || prev.kind !== "image";
  const last = !next || next.kind !== "image";
  const cardIn = first ? spring({ frame: f, fps, config: { damping: 15, stiffness: 170 } }) : 1;
  const boxIn = first ? spring({ frame: f - 9, fps, config: { damping: 14, stiffness: 160 } }) : 1;
  const leave = last ? interpolate(f, [durationInFrames - 12, durationInFrames], [1, 0], { ...clamp, easing: Easing.in(Easing.cubic) }) : 1;
  const s = Math.min(cardIn, leave);
  const wipe = first ? 1 : interpolate(f, [0, 7], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const t = f / Math.max(1, durationInFrames);

  // The source's headline, exactly as published (motionmedialabs keeps the story's headline up while the footage
  // changes under it). Its highlight sweeps across while the current sentence is spoken, then starts over.
  const title = source.title || headline;
  const now = beat.from + f / fps;
  // Fractional progress through the sentence. The line fills the current word and bridges into the next,
  // including on the last fully lit word. No whole-word snap.
  const frac = beat.s0 !== undefined && beat.s1 !== undefined && beat.s1 > beat.s0 ? (now - beat.s0) / (beat.s1 - beat.s0) : t;
  const textSize = title.length > 90 ? 34 : title.length > 60 ? 38 : 42;
  const label = (beat.label || "").toUpperCase();
  const credit = (beat.credit || "").replace(/^(Photo|Image|Video): /, "");

  return (
    <div style={{ position: "absolute", left: UNIT.left, top: UNIT.top, width: UNIT.width }}>
      <div style={{ borderRadius: 12, overflow: "hidden", background: "#FFFFFF", boxShadow: "0 24px 60px rgba(0,0,0,0.6)", opacity: Math.min(1, s * 1.3), transform: `translateY(${(1 - s) * 70}px)` }}>
        <div style={{ background: "#0A0A0A", padding: "12px 20px", display: "flex", alignItems: "center", justifyContent: "space-between", fontFamily: FONT, fontWeight: 900, fontSize: 24, color: "#FFFFFF", letterSpacing: 0.5 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <div style={{ width: 11, height: 11, borderRadius: 6, background: C.key }} />
            {source.name.replace(/ \(.*\)$/, "").toUpperCase()}
          </div>
          <div style={{ fontFamily: MONO, fontWeight: 700, fontSize: 18, color: "#D8D8D8" }}>{displayDate(source.published)}</div>
        </div>
        <div style={{ padding: "16px 24px 16px", fontFamily: SERIF, fontWeight: 600, fontSize: textSize, lineHeight: 1.2, color: "#111111" }}>
          <HighlightLine text={title} words={words} t={now} frac={frac} from={beat.s0} to={beat.s1} bridge="12px 0 0" />
        </div>
      </div>
      <div style={{ marginTop: 14, borderRadius: 12, overflow: "hidden", background: "#0A0A0A", boxShadow: "0 24px 60px rgba(0,0,0,0.6)", opacity: Math.min(1, boxIn * leave * 1.3), transform: `scale(${0.92 + 0.08 * Math.min(1, boxIn)})`, transformOrigin: "50% 0%" }}>
        <div style={{ padding: "10px 18px", display: "flex", alignItems: "center", justifyContent: "space-between", fontFamily: MONO, fontWeight: 800 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10, fontSize: 21, color: "#FFFFFF", letterSpacing: 1 }}>
            <div style={{ width: 10, height: 10, borderRadius: 5, background: beat.video ? "#FF3B30" : C.key }} />
            {label.length > 34 ? label.slice(0, 33) + "…" : label}
          </div>
          <div style={{ fontSize: 15, color: "#9A9A9A", letterSpacing: 0.5, maxWidth: 330, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{credit.toUpperCase()}</div>
        </div>
        <div style={{ position: "relative", height: UNIT.media, margin: "0 8px 8px", borderRadius: 6, overflow: "hidden", background: "#000" }}>
          {!first && prev?.image && <Media beat={{ ...prev, video: undefined }} index={index - 1} t={1} />}
          <div style={{ position: "absolute", inset: 0, clipPath: `inset(0 ${(1 - wipe) * 100}% 0 0)` }}>
            <Media beat={beat} index={index} t={t} />
          </div>
        </div>
      </div>
    </div>
  );
};
