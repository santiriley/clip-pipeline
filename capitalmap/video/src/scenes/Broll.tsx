import React from "react";
import { Easing, Img, OffthreadVideo, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { C, FONT, MONO } from "../theme";
import { Beat } from "../types";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const BOX = { left: 60, top: 540, width: 960, height: 800 };

/** One picture or clip filling the box, moving: footage plays (muted) with a gentle push, stills get a stronger one. */
const Media: React.FC<{ beat: Beat; index: number; t: number }> = ({ beat, index, t }) => {
  const push = index % 2 === 0;
  const dir = index % 4 < 2 ? 1 : -1;
  const amt = beat.video ? 0.05 : 0.14;
  const kb = push ? 1.03 + amt * t : 1.03 + amt - amt * t;
  const style: React.CSSProperties = {
    position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover",
    transform: `scale(${kb}) translateX(${dir * (-18 + 36 * t)}px)`,
  };
  return beat.video ? <OffthreadVideo src={staticFile(beat.video)} muted style={style} /> : <Img src={staticFile(beat.image!)} style={style} />;
};

/**
 * B-roll in a headline-style box over the moving map (motionmedialabs style): the box springs in when a run of shots
 * starts, the next shot wipes across inside it (the previous one stays underneath until covered), and the box
 * drops out when the run ends. A label bar says what we're looking at; the credit sits under the box.
 */
export const Broll: React.FC<{ beat: Beat; index: number; prev?: Beat; next?: Beat }> = ({ beat, index, prev, next }) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  if (!beat.image) return null;
  const first = !prev || prev.kind !== "image";
  const last = !next || next.kind !== "image";
  const enter = first ? spring({ frame: f, fps, config: { damping: 15, stiffness: 170 } }) : 1;
  const leave = last ? interpolate(f, [durationInFrames - 7, durationInFrames], [1, 0], { ...clamp, easing: Easing.in(Easing.cubic) }) : 1;
  const s = Math.min(enter, leave);
  const wipe = first ? 1 : interpolate(f, [0, 7], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const t = f / Math.max(1, durationInFrames);
  const label = (beat.label || "").toUpperCase();
  const credit = (beat.credit || "").replace(/^(Photo|Image|Video): /, "");
  return (
    <div style={{ position: "absolute", left: BOX.left, top: BOX.top, width: BOX.width, opacity: Math.min(1, s * 1.3), transform: `translateY(${(1 - s) * 80}px) scale(${0.88 + 0.12 * s})` }}>
      <div style={{ borderRadius: 16, overflow: "hidden", background: "#0A0A0A", boxShadow: "0 30px 80px rgba(0,0,0,0.7)" }}>
        <div style={{ padding: "14px 22px", display: "flex", alignItems: "center", gap: 14, fontFamily: MONO, fontWeight: 800, fontSize: 26, color: "#FFFFFF", letterSpacing: 1.5 }}>
          <div style={{ width: 13, height: 13, borderRadius: 7, background: beat.video ? "#FF3B30" : C.key }} />
          <div style={{ whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{label.length > 46 ? label.slice(0, 45) + "…" : label}</div>
        </div>
        <div style={{ position: "relative", height: BOX.height, margin: "0 8px 8px", borderRadius: 8, overflow: "hidden", background: "#000" }}>
          {!first && prev?.image && <Media beat={{ ...prev, video: undefined }} index={index - 1} t={1} />}
          <div style={{ position: "absolute", inset: 0, clipPath: `inset(0 ${(1 - wipe) * 100}% 0 0)` }}>
            <Media beat={beat} index={index} t={t} />
          </div>
        </div>
      </div>
      {credit && (
        <div style={{ marginTop: 12, textAlign: "right", fontFamily: FONT, fontSize: 20, color: "rgba(255,255,255,0.7)", textShadow: "0 2px 6px rgba(0,0,0,0.9)" }}>
          {credit.length > 70 ? credit.slice(0, 69) + "…" : credit}
        </div>
      )}
    </div>
  );
};
