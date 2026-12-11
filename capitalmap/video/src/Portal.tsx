import React from "react";
import { C } from "./theme";
import { paperBackdrop } from "./scenes/Paper";

/**
 * A full-screen visual that opens out of a point on the map and closes back into it (Scaled Thinking cuts from the
 * object to a full black or white "paper" scene and back; on a map channel the object is the company's pin).
 * `p` is 0 (closed, just the pin) to 1 (the visual fills the frame). The map behind is driven by the same `p`, so the
 * camera dives into the pin while the iris opens and surfaces while it closes.
 */
export const Portal: React.FC<{ p: number; x: number; y: number; paper?: boolean; children: React.ReactNode }> = ({ p, x, y, paper, children }) => {
  if (p <= 0) return null;
  const far = Math.max(Math.hypot(x, y), Math.hypot(1080 - x, y), Math.hypot(x, 1920 - y), Math.hypot(1080 - x, 1920 - y));
  const r = 6 + (far + 40) * p;
  const ring = p < 1 ? 1 - p : 0;
  return (
    <>
      <div style={{ position: "absolute", inset: 0, clipPath: `circle(${r}px at ${x}px ${y}px)` }}>
        <div
          style={paper ? { position: "absolute", inset: 0, ...paperBackdrop } : {
            position: "absolute",
            inset: 0,
            background: "#05070B",
            backgroundImage:
              "radial-gradient(ellipse 70% 40% at 50% 38%, rgba(61,220,151,0.16) 0%, rgba(61,220,151,0) 70%), linear-gradient(rgba(255,255,255,0.045) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.045) 1px, transparent 1px)",
            backgroundSize: "100% 100%, 72px 72px, 72px 72px",
          }}
        />
        <div style={{ position: "absolute", inset: 0, opacity: Math.min(1, p * 1.6), transform: `scale(${0.9 + 0.1 * p})`, transformOrigin: `${x}px ${y}px` }}>{children}</div>
      </div>
      {ring > 0 && (
        <svg width={1080} height={1920} style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
          <circle cx={x} cy={y} r={r} fill="none" stroke={C.key} strokeWidth={6} strokeOpacity={0.9 * ring} />
          <circle cx={x} cy={y} r={r + 14} fill="none" stroke={C.key} strokeWidth={2} strokeOpacity={0.4 * ring} />
        </svg>
      )}
    </>
  );
};
