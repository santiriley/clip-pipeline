import React from "react";
import { Easing, Img, interpolate, spring, staticFile, useCurrentFrame } from "remotion";
import { C, FONT, FPS, MONO } from "../theme";
import { Episode } from "../types";

/** How long the cover holds before it wipes up off the map. Frame 0 is also the Instagram/TikTok grid thumbnail. */
export const PUNCH_FRAMES = Math.round(1.15 * FPS);
const OUT = 8; // frames of the wipe

const INK = "#0B0F14";
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/**
 * The cover, modeled on the one-word openers that work in news Reels: a solid brand-green field, one giant dark word
 * (the story in a word), the famous face cut out and standing in front of the word, and a tilted label strip with the
 * sourced fact. Everything is already on screen at frame 0 (it is the thumbnail); only small settles move after that.
 */
export const Punch: React.FC<{ ep: Episode }> = ({ ep }) => {
  const frame = useCurrentFrame();
  const p = ep.punch;
  if (!p?.word || frame >= PUNCH_FRAMES) return null;
  const word = p.word.toUpperCase();
  const cut = !!p.cutout;
  // Size the word to the frame: ~0.62 em per glyph in Inter Black, 1000 px usable width.
  const size = Math.min(cut ? 330 : 380, Math.floor(1000 / Math.max(2, word.length * 0.66)));
  const wipe = interpolate(frame, [PUNCH_FRAMES - OUT, PUNCH_FRAMES], [0, 1], { ...clamp, easing: Easing.in(Easing.cubic) });
  const settle = spring({ frame, fps: FPS, config: { damping: 18, stiffness: 120 }, from: 1.06, to: 1 });
  const faceRise = interpolate(frame, [0, PUNCH_FRAMES], [0, -18], clamp);
  const label = (p.label || "").toUpperCase();
  const wordTop = cut ? 560 : 640;
  return (
    <div style={{ position: "absolute", inset: 0, overflow: "hidden", transform: `translateY(${-wipe * 1920}px)` }}>
      <div style={{ position: "absolute", inset: 0, background: `radial-gradient(120% 80% at 50% 35%, #4BE6A4 0%, ${C.money} 45%, #23B178 100%)` }} />
      <div style={{ position: "absolute", top: wordTop - 70, width: "100%", textAlign: "center", fontFamily: MONO, fontSize: 30,
        letterSpacing: 12, color: INK, opacity: 0.8, fontWeight: 600 }}>A CAPITAL MAP STORY</div>
      <div style={{ position: "absolute", top: wordTop, width: "100%", textAlign: "center", fontFamily: FONT, fontWeight: 900,
        fontSize: size, lineHeight: 0.9, letterSpacing: -size * 0.04, color: INK, transform: `scale(${settle})`, whiteSpace: "nowrap" }}>
        {word}
      </div>
      {cut && (
        <Img src={staticFile(p.cutout!)} style={{ position: "absolute", left: "50%", bottom: -40 + faceRise, height: 1290, maxWidth: 1080,
          objectFit: "contain", objectPosition: "bottom", transform: "translateX(-50%)", filter: "drop-shadow(0 18px 40px rgba(0,0,0,0.35))" }} />
      )}
      {label && (
        <div style={{ position: "absolute", left: 0, right: 0, top: cut ? 1440 : 1080, display: "flex", justifyContent: "center" }}>
          <div style={{ transform: "rotate(-3deg)", background: C.text, border: `6px solid ${INK}`, padding: "14px 34px",
            fontFamily: FONT, fontWeight: 900, fontSize: label.length > 22 ? 58 : 76, color: INK, maxWidth: 960,
            textAlign: "center", lineHeight: 1.05, boxShadow: "0 14px 30px rgba(0,0,0,0.25)" }}>{label}</div>
        </div>
      )}
      {p.credit && cut && (
        <div style={{ position: "absolute", right: 30, top: 120, fontFamily: MONO, fontSize: 18, color: INK, opacity: 0.6 }}>{p.credit}</div>
      )}
    </div>
  );
};
