import React from "react";
import { Easing, Img, OffthreadVideo, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { hasMedia } from "../media";
import { HighlightLine } from "../HighlightLine";
import { C, FONT, MONO, SERIF } from "../theme";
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

/** A round badge with an icon of what's being said (plane, chip, factory), hanging off the box's top-left corner.
 * It pops whenever the icon changes; the same icon across shots just stays. */
export const IconBadge: React.FC<{ svg?: string; prev?: string; size?: number }> = ({ svg, prev, size = 118 }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (!svg) return null;
  const s = svg === prev ? 1 : spring({ frame: f - 4, fps, config: { damping: 11, stiffness: 190 } });
  return (
    // It sat 0.42 of its size above the picture and covered the last line of a two-line headline above it (breakdown
    // test, Dec 14: "...Takes Us Next"); now it pokes only into the 14px gap.
    <div style={{ position: "absolute", left: -size * 0.32, top: -size * 0.1, width: size, height: size, borderRadius: size, background: "#FFFFFF", boxShadow: "0 10px 30px rgba(0,0,0,0.55)", display: "flex", alignItems: "center", justifyContent: "center", transform: `scale(${s}) rotate(${(1 - s) * -25}deg)`, zIndex: 5 }}>
      <svg viewBox="0 0 256 256" width={size * 0.6} height={size * 0.6} style={{ color: "#0A0A0A" }} dangerouslySetInnerHTML={{ __html: svg }} />
    </div>
  );
};

/**
 * Dot-and-line callout over the picture (the reels label the object itself, "CPU", "GPU"): a pulsing dot near the
 * middle, where the subject usually sits, and a leader line that draws out to a black tag in the top-left corner.
 */
export const Callout: React.FC<{ label: string; f: number; w: number; h: number }> = ({ label, f, w, h }) => {
  if (!label) return null;
  const dot: [number, number] = [w * 0.58, h * 0.52];
  const elbow: [number, number] = [w * 0.34, 62];
  const end: [number, number] = [w * 0.06 + 10, 62];
  const len = Math.hypot(dot[0] - elbow[0], dot[1] - elbow[1]) + (elbow[0] - end[0]);
  const draw = interpolate(f, [3, 13], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const tag = interpolate(f, [10, 16], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const dotIn = spring({ frame: f, fps: 30, config: { damping: 12, stiffness: 200 } });
  const pulse = (f % 30) / 30;
  return (
    <>
      <svg width={w} height={h} style={{ position: "absolute", inset: 0, overflow: "visible" }}>
        <circle cx={dot[0]} cy={dot[1]} r={14 + 34 * pulse} fill="none" stroke="#FFFFFF" strokeWidth={3} strokeOpacity={0.7 * (1 - pulse) * dotIn} />
        <polyline points={`${dot[0]},${dot[1]} ${elbow[0]},${elbow[1]} ${end[0]},${end[1]}`} fill="none" stroke="#FFFFFF" strokeWidth={4} strokeDasharray={len} strokeDashoffset={len * (1 - draw)} style={{ filter: "drop-shadow(0 2px 4px rgba(0,0,0,0.8))" }} />
        <circle cx={dot[0]} cy={dot[1]} r={13 * dotIn} fill={C.key} stroke="#FFFFFF" strokeWidth={4} />
      </svg>
      <div style={{ position: "absolute", left: 18, top: 62 - 26, opacity: tag, transform: `translateX(${(1 - tag) * -20}px)`, maxWidth: "62%", display: "flex", alignItems: "stretch", boxShadow: "0 6px 20px rgba(0,0,0,0.6)" }}>
        <div style={{ width: 8, background: C.key }} />
        <div style={{ background: "#0A0A0A", padding: "10px 16px", fontFamily: MONO, fontWeight: 800, fontSize: 22, color: "#FFFFFF", letterSpacing: 1.5, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{label}</div>
      </div>
    </>
  );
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
  // A picture credited to a bare web address ("ADONIS.IO") is a shot of a web page, full of its own text: the
  // callout tag would print over the page's headings (it covered Adonis's "Actions" panel), and the bar above
  // already names the site, so a page shot gets no callout.
  const pageShot = /^[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}$/i.test(credit.trim());

  return (
    <div style={{ position: "absolute", left: UNIT.left, top: UNIT.top, width: UNIT.width }}>
      <div style={{ borderRadius: 14, overflow: "hidden", background: st.bg, boxShadow: "0 30px 80px rgba(0,0,0,0.7)", opacity: Math.min(1, s * 1.3), transform: `translateY(${(1 - s) * 70}px)` }}>
        <OutletHeader name={source.name} logo={source.logo} published={source.published} pad="12px 20px" />
        <div style={{ padding: "18px 26px 18px", fontFamily: st.serif ? SERIF : FONT, fontWeight: st.serif ? 600 : 800, fontSize: textSize, lineHeight: 1.18, letterSpacing: st.serif ? 0 : -0.4, color: st.ink }}>
          <HighlightLine text={title} words={words} t={now} frac={frac} from={beat.s0} to={beat.s1} bridge="12px 0 0" color={st.hi} />
        </div>
      </div>
      <div style={{ position: "relative", marginTop: 14 }}>
      <IconBadge svg={beat.icon} prev={first ? undefined : prev?.icon} />
      <div style={{ borderRadius: 12, overflow: "hidden", background: "#0A0A0A", boxShadow: "0 30px 80px rgba(0,0,0,0.7)", opacity: Math.min(1, boxIn * leave * 1.3), transform: `scale(${0.92 + 0.08 * Math.min(1, boxIn)})`, transformOrigin: "50% 0%" }}>
        <FootageBar source={credit || source.name} kind={beat.video ? "FOOTAGE" : "PHOTO"} live={!!beat.video} inset={!!beat.icon} />
        <div style={{ position: "relative", height: UNIT.media, margin: "0 8px 8px", borderRadius: 6, overflow: "hidden", background: "#000" }}>
          {!first && prev?.image && <Media beat={{ ...prev, video: undefined }} index={index - 1} t={1} />}
          <div style={{ position: "absolute", inset: 0, clipPath: `inset(0 ${(1 - wipe) * 100}% 0 0)` }}>
            <Media beat={beat} index={index} t={t} />
          </div>
          <FootageChyron label="" progress={t} />
            <Callout label={pageShot ? "" : label} f={f} w={UNIT.width - 16} h={UNIT.media} />
        </div>
      </div>
      </div>
    </div>
  );
};
