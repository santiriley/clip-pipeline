import React from "react";
import { AbsoluteFill } from "remotion";
import { C, FONT, MONO } from "./theme";
import { Episode } from "./types";

/** Brand chrome on every frame: background, top bar, source line. */
export const Frame: React.FC<{ ep: Episode; children: React.ReactNode }> = ({ ep, children }) => (
  <AbsoluteFill style={{ background: `radial-gradient(120% 80% at 50% 35%, ${C.bg1} 0%, ${C.bg0} 70%)` }}>
    <AbsoluteFill
      style={{
        backgroundImage: `linear-gradient(${C.grid} 1px, transparent 1px), linear-gradient(90deg, ${C.grid} 1px, transparent 1px)`,
        backgroundSize: "60px 60px",
        opacity: 0.5,
      }}
    />
    {children}
    <div
      style={{
        position: "absolute",
        top: 120,
        left: 70,
        right: 70,
        display: "flex",
        justifyContent: "space-between",
        alignItems: "center",
        fontFamily: FONT,
        color: C.text,
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: 18 }}>
        <div style={{ width: 22, height: 22, borderRadius: 11, background: C.money, boxShadow: `0 0 18px ${C.money}` }} />
        <div style={{ fontWeight: 900, fontSize: 40, letterSpacing: 6 }}>CAPITAL MAP</div>
      </div>
      <div style={{ fontFamily: MONO, fontSize: 30, color: C.muted }}>{ep.date}</div>
    </div>
    <div
      style={{
        position: "absolute",
        top: 1590,
        left: 70,
        right: 70,
        textAlign: "center",
        fontFamily: MONO,
        fontSize: 24,
        color: C.muted,
      }}
    >
      Source: {ep.source.name}
    </div>
  </AbsoluteFill>
);
