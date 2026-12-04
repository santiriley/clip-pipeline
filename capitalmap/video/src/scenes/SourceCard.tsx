import React from "react";
import { Img, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { C, FONT, MONO } from "../theme";
import { Episode } from "../types";

/** The source article, as proof: a screenshot of its headline, or a card with its title when there's no screenshot. */
export const SourceCard: React.FC<{ ep: Episode; delay?: number; top?: number }> = ({ ep, delay = 18, top = 700 }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame: f - delay, fps, config: { damping: 15, stiffness: 120 } });
  const src = ep.source;
  if (!src.shot && !src.title) return null;
  return (
    <div
      style={{
        position: "absolute",
        left: 90,
        right: 90,
        top,
        opacity: s,
        transform: `translateY(${(1 - s) * 80}px) rotate(${-1.5 * s}deg)`,
        fontFamily: FONT,
      }}
    >
      <div
        style={{
          background: "#FFFFFF",
          borderRadius: 18,
          overflow: "hidden",
          boxShadow: "0 30px 80px rgba(0,0,0,0.55)",
          border: `4px solid ${C.money}`,
        }}
      >
        {src.shot ? (
          <Img src={staticFile(src.shot)} style={{ width: "100%", display: "block", maxHeight: 520, objectFit: "cover", objectPosition: "top" }} />
        ) : (
          <div style={{ padding: "34px 38px", color: "#111" }}>
            <div style={{ fontFamily: MONO, fontSize: 26, color: "#666", letterSpacing: 2 }}>{src.name.toUpperCase()}</div>
            <div style={{ marginTop: 14, fontWeight: 800, fontSize: 48, lineHeight: 1.12 }}>{src.title}</div>
            {src.published && <div style={{ marginTop: 16, fontSize: 28, color: "#666" }}>{src.published}</div>}
          </div>
        )}
      </div>
      <div style={{ marginTop: 18, display: "flex", alignItems: "center", gap: 12, fontFamily: MONO, fontSize: 26, color: C.muted }}>
        <span style={{ color: C.money, fontWeight: 700 }}>SOURCE</span>
        <span>{src.name}{src.published ? ` · ${src.published}` : ""}</span>
      </div>
    </div>
  );
};
