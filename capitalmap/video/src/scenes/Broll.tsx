import React from "react";
import { Easing, Img, interpolate, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { MONO } from "../theme";
import { Beat } from "../types";

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/**
 * One b-roll shot, full frame, always moving: a punch-in cut, then a slow push or pull with a drift whose direction
 * alternates shot to shot. Landscape pictures sit full-width over a blurred, darkened copy of themselves instead of
 * being cropped to a sliver of the 9:16 frame.
 */
export const Broll: React.FC<{ beat: Beat; index: number }> = ({ beat, index }) => {
  const f = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  if (!beat.image) return null;
  const k = f / Math.max(1, durationInFrames);
  const push = index % 2 === 0;
  const dir = index % 4 < 2 ? 1 : -1;
  const cut = interpolate(f, [0, 5], [1.12, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const kb = push ? 1.04 + 0.12 * k : 1.16 - 0.12 * k;
  const dx = dir * (-30 + 60 * k);
  const wide = (beat.w ?? 1) / (beat.h ?? 1) > 0.9;
  const src = staticFile(beat.image);
  const out = interpolate(f, [durationInFrames - 2, durationInFrames], [1, 0.85], clamp);
  return (
    <div style={{ position: "absolute", inset: 0, overflow: "hidden", background: "#000", opacity: out }}>
      {wide ? (
        <>
          <Img src={src} style={{ position: "absolute", inset: -60, width: "calc(100% + 120px)", height: "calc(100% + 120px)", objectFit: "cover", filter: "blur(38px) brightness(0.45)" }} />
          <div style={{ position: "absolute", left: 0, right: 0, top: 560, height: 1080 * ((beat.h ?? 9) / (beat.w ?? 16)) * 1.25, transform: `scale(${cut * kb}) translateX(${dx}px)` }}>
            <Img src={src} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
          </div>
        </>
      ) : (
        <Img src={src} style={{ position: "absolute", inset: 0, width: "100%", height: "100%", objectFit: "cover", transform: `scale(${cut * kb}) translateX(${dx}px)` }} />
      )}
      {/* Captions sit at the top: keep them readable over any picture. */}
      <div style={{ position: "absolute", left: 0, right: 0, top: 0, height: 520, background: "linear-gradient(rgba(0,0,0,0.72), rgba(0,0,0,0))" }} />
      {beat.credit && (
        <div style={{ position: "absolute", left: 40, right: 40, top: 1450, textAlign: "right", fontFamily: MONO, fontSize: 20, color: "rgba(255,255,255,0.75)", textShadow: "0 2px 6px rgba(0,0,0,0.9)" }}>
          {beat.credit.length > 70 ? beat.credit.slice(0, 69) + "…" : beat.credit}
        </div>
      )}
    </div>
  );
};
