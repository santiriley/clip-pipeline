import React from "react";
import { Audio, Easing, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { Captions } from "./Captions";
import { Frame } from "./Frame";
import { Globe } from "./Globe";
import { fitCamera, ll } from "./geo";
import { C, FONT, FPS, MONO } from "./theme";
import { layout, sceneWords } from "./timing";
import { City, Episode, Word } from "./types";

type FirmDeal = { company: string; round: string; amount: string; role: string; source?: string };
type Firm = { name: string; city: City; deals: FirmDeal[] };
type MapScene = { kind: string; narration: string; firm?: string; audio?: string; audioOffsetSec?: number; words?: Word[]; durationSec?: number };

export type InvestorMapProps = {
  hookText?: string;
  series?: string;
  headline?: string;
  sector?: { name: string };
  firms: Firm[];
  investors: { name: string; city: City; lead: boolean }[];
  scenes: MapScene[];
  take?: string;
};

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = Easing.inOut(Easing.cubic);
// Three Menlo Park pins share one tag on the wide shot. Short labels keep that tag on screen.
const SHORT: Record<string, string> = {
  "Andreessen Horowitz": "a16z",
  "Lightspeed Venture Partners": "Lightspeed",
  "Motive Partners": "Motive",
};

/** Globe of the firms that wrote the first checks. Pins are fund headquarters, not the startups. */
export const InvestorMap: React.FC<InvestorMapProps> = (ep) => {
  const frame = useCurrentFrame();
  const { timed, total } = layout(ep as unknown as Episode);
  const firms = ep.firms || [];
  const fit = fitCamera(firms.map((f) => f.city));
  const cur = timed.find((t) => frame >= t.from && frame < t.from + t.frames) ?? timed[timed.length - 1];
  const local = (frame - cur.from) / Math.max(1, cur.frames);
  const curScene = cur.scene as MapScene;
  const active = firms.find((f) => f.name === curScene.firm);
  const shown = cur.scene.kind === "map" && active ? [active] : firms;
  const solo = Boolean(active) && cur.scene.kind === "map";
  const investors = shown.map((f) => ({
    name: solo ? f.name : SHORT[f.name] || f.name,
    lead: true,
    city: f.city,
  }));
  const home = active ? ll(active.city) : fit.center;
  let center = fit.center;
  let R = fit.R;
  let dim = 0;
  let labels = 1;
  if (cur.scene.kind === "hook") {
    const punch = interpolate(frame - cur.from, [0, 1.1 * FPS], [0.72, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
    R = Math.min(2400, fit.R * 1.35) * punch;
    center = fit.center;
  } else if (cur.scene.kind === "map") {
    const z = interpolate(local, [0, 0.35], [0, 1], { ...clamp, easing: ease });
    R = Math.exp(interpolate(z, [0, 1], [Math.log(fit.R), Math.log(Math.min(2800, fit.R * 2.4))]));
    center = home;
  } else {
    const z = interpolate(local, [0, 0.5], [0, 1], { ...clamp, easing: ease });
    R = Math.exp(interpolate(z, [0, 1], [Math.log(fit.R), Math.log(520)]));
    dim = 0.45;
    labels = 1 - z;
  }
  const keywords = firms.flatMap((f) => [f.name, f.city.name, ...f.deals.map((d) => d.company)]).flatMap((k) => k.split(/[\s,]+/)).filter((k) => k.length > 2);

  return (
    <Frame ep={ep as unknown as Episode}>
      <Globe center={center} R={R} cy={700} investors={investors} labels={labels} dim={dim} pulse={frame} flags groupRad={0.0004} />
      {timed.map(({ scene, from, frames, index }) => {
        const last = index === timed.length - 1;
        const firm = firms.find((f) => f.name === (scene as MapScene).firm);
        return (
          <Sequence key={index} from={from} durationInFrames={last ? total - from : frames} layout="none">
            {scene.kind === "hook" && <Hook ep={ep} />}
            {scene.kind === "map" && firm && <FirmCard firm={firm} />}
            {scene.kind === "take" && <Payoff text={ep.take || scene.narration} />}
            {scene.audio && <Audio src={staticFile(scene.audio)} trimBefore={Math.round((scene.audioOffsetSec ?? 0) * FPS)} />}
            <Captions words={sceneWords(scene as unknown as Episode["scenes"][number])} keywords={keywords} />
          </Sequence>
        );
      })}
    </Frame>
  );
};

const Hook: React.FC<{ ep: InvestorMapProps }> = ({ ep }) => (
  <div style={{ position: "absolute", left: 64, right: 64, top: 1080, textAlign: "center" }}>
    {ep.series && (
      <div style={{ display: "inline-block", background: C.money, color: "#05080D", fontFamily: MONO, fontWeight: 800, fontSize: 28, letterSpacing: 3, padding: "8px 18px", borderRadius: 8 }}>
        {ep.series}
      </div>
    )}
    <div style={{ marginTop: 28, fontFamily: FONT, fontWeight: 800, fontSize: 92, lineHeight: 0.95, letterSpacing: -2, color: "#F4F7FB", textShadow: "0 10px 40px rgba(0,0,0,0.65)" }}>
      {ep.hookText || ep.headline}
    </div>
  </div>
);

const FirmCard: React.FC<{ firm: Firm }> = ({ firm }) => (
  <div style={{ position: "absolute", left: 56, right: 56, top: 1180 }}>
    <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 28, letterSpacing: 3, color: C.money }}>{firm.city.name.toUpperCase()}</div>
    <div style={{ fontFamily: FONT, fontWeight: 800, fontSize: 72, lineHeight: 1, letterSpacing: -1.5, color: "#F4F7FB", marginTop: 8 }}>{firm.name}</div>
    {firm.deals.slice(0, 2).map((d) => (
      <div key={d.company + d.round} style={{ marginTop: 22, background: "rgba(8,14,24,0.82)", borderLeft: `8px solid ${d.role === "led" ? C.lead : C.other}`, padding: "16px 22px" }}>
        <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 26, letterSpacing: 2, color: d.role === "led" ? C.lead : C.other }}>
          {d.role === "led" ? "LED" : "JOINED"} · {d.round.toUpperCase()}{d.amount ? ` · ${d.amount}` : ""}
        </div>
        <div style={{ fontFamily: FONT, fontWeight: 750, fontSize: 40, color: "#F4F7FB", marginTop: 4 }}>{d.company}</div>
      </div>
    ))}
  </div>
);

const Payoff: React.FC<{ text: string }> = ({ text }) => {
  const line = text.split(". ").slice(-1)[0]?.replace(/\.$/, "") || "Save this before you raise";
  return (
    <div style={{ position: "absolute", left: 64, right: 64, top: 1180, textAlign: "center" }}>
      <div style={{ fontFamily: FONT, fontWeight: 800, fontSize: 78, lineHeight: 1.02, letterSpacing: -1.5, color: "#F4F7FB" }}>{line}</div>
    </div>
  );
};
