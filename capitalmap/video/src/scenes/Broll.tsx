import React from "react";
import { Easing, Img, OffthreadVideo, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { hasMedia } from "../media";
import { HighlightLine } from "../HighlightLine";
import { FONT, SERIF } from "../theme";
import { FootageBar, FootageChyron, OutletHeader, outletStyle } from "./SourceCard";
import { Beat, Word } from "../types";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
// The same footprint as the hook's headline card + media inset, so the whole video reads as one system.
const UNIT = { left: 100, width: 880, top: 700, media: 440 };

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
export const Broll: React.FC<{ beat: Beat; index: number; prev?: Beat; next?: Beat; words: Word[]; source: { name: string; title?: string; published?: string; logo?: string }; headline: string }> = ({ beat, index, prev, next, words, source, headline }) => {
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
  const textSize = title.length > 90 ? 38 : title.length > 60 ? 42 : 46;
  const st = outletStyle(source.name);
  const label = (beat.label || "").toUpperCase();
  const credit = (beat.credit || "").replace(/^(Photo|Image|Video): /, "");

  return (
    <div style={{ position: "absolute", left: UNIT.left, top: UNIT.top, width: UNIT.width }}>
      <div style={{ borderRadius: 14, overflow: "hidden", background: st.bg, boxShadow: "0 30px 80px rgba(0,0,0,0.7)", opacity: Math.min(1, s * 1.3), transform: `translateY(${(1 - s) * 70}px)` }}>
        <OutletHeader name={source.name} logo={source.logo} published={source.published} pad="12px 20px" />
        <div style={{ padding: "18px 26px 18px", fontFamily: st.serif ? SERIF : FONT, fontWeight: st.serif ? 600 : 800, fontSize: textSize, lineHeight: 1.18, letterSpacing: st.serif ? 0 : -0.4, color: st.ink }}>
          <HighlightLine text={title} words={words} t={now} frac={frac} from={beat.s0} to={beat.s1} bridge="12px 0 0" color={st.hi} />
        </div>
      </div>
      <div style={{ marginTop: 14, borderRadius: 12, overflow: "hidden", background: "#0A0A0A", boxShadow: "0 30px 80px rgba(0,0,0,0.7)", opacity: Math.min(1, boxIn * leave * 1.3), transform: `scale(${0.92 + 0.08 * Math.min(1, boxIn)})`, transformOrigin: "50% 0%" }}>
        <FootageBar source={credit || source.name} kind={beat.video ? "FOOTAGE" : "PHOTO"} live={!!beat.video} />
        <div style={{ position: "relative", height: UNIT.media, margin: "0 8px 8px", borderRadius: 6, overflow: "hidden", background: "#000" }}>
          {!first && prev?.image && <Media beat={{ ...prev, video: undefined }} index={index - 1} t={1} />}
          <div style={{ position: "absolute", inset: 0, clipPath: `inset(0 ${(1 - wipe) * 100}% 0 0)` }}>
            <Media beat={beat} index={index} t={t} />
          </div>
          <FootageChyron label={label} progress={t} />
        </div>
      </div>
    </div>
  );
};
