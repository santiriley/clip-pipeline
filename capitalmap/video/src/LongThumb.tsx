import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { Globe } from "./Globe";
import { LatMark, LongEp } from "./Longform";
import { C, FONT, MONO } from "./theme";

export const TW = 1280;
export const TH = 720;

/**
 * YouTube thumbnail ("click to unpause"): the moment before the twist. A big green number frozen mid-story, the
 * famous logo it's about, and 2-3 words that don't repeat the title. Night globe behind, arcs out of the firm.
 */
export type Thumb = { number: string; text: string; logo?: string };

export const LongThumb: React.FC<LongEp & { thumb?: Thumb }> = (ep) => {
  const th = ep.thumb ?? { number: "$150,000", text: "SOLD TOO EARLY" };
  const logo = th.logo ? ep.pins[th.logo]?.logo : undefined;
  const pins = ["london", "israel", "china", "india"].filter((id) => ep.pins[id]);
  return (
    <AbsoluteFill style={{ background: "#03060B", overflow: "hidden" }}>
      <div style={{ position: "absolute", left: 0, top: 360 - 960, width: TW, height: 1920 }}>
        <Globe
          center={[-95, 34]}
          R={620}
          cy={960}
          width={TW}
          cx={930}
          flags={false}
          labels={0}
          company={{ ...ep.home, what: "" }}
          investors={pins.map((id) => ({ name: ep.pins[id].name, city: ep.pins[id].city, lead: true }))}
          arcs={pins.map(() => 1)}
          tint={0.3}
          pulse={20}
          outward
        />
      </div>
      <AbsoluteFill style={{ background: "linear-gradient(90deg, rgba(3,6,11,0.95) 0%, rgba(3,6,11,0.75) 45%, rgba(3,6,11,0) 75%)" }} />
      <div style={{ position: "absolute", left: 56, top: 60, fontFamily: FONT, color: "#FFF" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 28 }}>
          {logo && (
            <div style={{ width: 150, height: 150, background: "#FFF", borderRadius: 26, display: "flex", alignItems: "center", justifyContent: "center", boxShadow: "0 10px 30px rgba(0,0,0,0.6)" }}>
              <Img src={staticFile(logo)} style={{ width: 112, height: 112, objectFit: "contain" }} />
            </div>
          )}
          <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 34, letterSpacing: 4, color: C.money }}>1978</div>
        </div>
        <div style={{ marginTop: 26, fontWeight: 900, fontSize: 190, lineHeight: 0.9, letterSpacing: -8, color: C.money, textShadow: "0 8px 30px rgba(0,0,0,0.8)" }}>{th.number}</div>
        <div style={{ marginTop: 26, fontWeight: 900, fontSize: 92, lineHeight: 0.95, letterSpacing: -2, maxWidth: 760, textShadow: "0 6px 24px rgba(0,0,0,0.9)" }}>{th.text}</div>
      </div>
      <div style={{ position: "absolute", right: 40, bottom: 34, opacity: 0.85 }}>
        <LatMark size={44} />
      </div>
    </AbsoluteFill>
  );
};
