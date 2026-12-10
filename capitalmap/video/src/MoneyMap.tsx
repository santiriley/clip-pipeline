import React from "react";
import { Audio, Easing, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { Captions } from "./Captions";
import { Frame } from "./Frame";
import { Globe } from "./Globe";
import { fitCamera, ll } from "./geo";
import { C, FONT, FPS, MONO } from "./theme";
import { layout, sceneWords } from "./timing";
import { City, Episode, Word } from "./types";

type Place = { id: string; name: string; lat: number; lon: number };
type MapScene = {
  kind: string;
  narration: string;
  place?: string;
  audio?: string;
  audioOffsetSec?: number;
  words?: Word[];
  durationSec?: number;
};

export type MoneyMapProps = {
  series?: string;
  hookText?: string;
  headline?: string;
  card?: string;
  amountDisplay?: string;
  category?: string;
  places: Place[];
  scenes: MapScene[];
  take?: string;
};

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = Easing.inOut(Easing.cubic);

const cityOf = (p: Place): City => ({ name: p.name, lat: p.lat, lon: p.lon });

/** Geography puzzle: each scene is a new card and a new camera, so the open cuts three times inside ten seconds. */
export const MoneyMap: React.FC<MoneyMapProps> = (ep) => {
  const frame = useCurrentFrame();
  const { timed, total } = layout(ep as unknown as Episode);
  const places = ep.places || [];
  const fit = fitCamera(places.map(cityOf));
  const cur = timed.find((t) => frame >= t.from && frame < t.from + t.frames) ?? timed[timed.length - 1];
  const local = (frame - cur.from) / Math.max(1, cur.frames);
  const scene = cur.scene as MapScene;
  const active = places.find((p) => p.id === scene.place) ?? places[0];
  const wide = scene.kind === "hook" || scene.kind === "deal" || scene.kind === "take";
  const shown = wide ? places : active ? [active] : places;
  const investors = shown.map((p, i) => ({
    name: p.name,
    lead: i === 0,
    city: cityOf(p),
  }));
  const home = active ? ll(cityOf(active)) : fit.center;
  let center = fit.center;
  let R = fit.R;
  let dim = 0;
  if (scene.kind === "hook") {
    const punch = interpolate(frame - cur.from, [0, 0.9 * FPS], [0.62, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
    R = Math.min(2200, fit.R * 1.15) * punch;
    center = fit.center;
  } else if (scene.kind === "map") {
    const z = interpolate(local, [0, 0.28], [0, 1], { ...clamp, easing: ease });
    R = Math.exp(interpolate(z, [0, 1], [Math.log(Math.max(fit.R, 480)), Math.log(Math.min(3200, fit.R * 2.8))]));
    center = home;
  } else if (scene.kind === "deal") {
    const z = interpolate(local, [0, 0.35], [0, 1], { ...clamp, easing: ease });
    R = Math.exp(interpolate(z, [0, 1], [Math.log(fit.R * 1.4), Math.log(Math.max(520, fit.R * 0.85))]));
    dim = 0.28;
  } else {
    const z = interpolate(local, [0, 0.45], [0, 1], { ...clamp, easing: ease });
    R = Math.exp(interpolate(z, [0, 1], [Math.log(fit.R), Math.log(460)]));
    dim = 0.5;
  }
  const keywords = places.flatMap((p) => p.name.split(/[\s,]+/)).filter((k) => k.length > 2);

  return (
    <Frame ep={ep as unknown as Episode}>
      <Globe center={center} R={R} cy={700} investors={investors} labels={1} dim={dim} pulse={frame} flags groupRad={0.04} />
      {timed.map(({ scene: raw, from, frames, index }) => {
        const last = index === timed.length - 1;
        const shot = raw as MapScene;
        const place = places.find((p) => p.id === shot.place);
        return (
          <Sequence key={index} from={from} durationInFrames={last ? total - from : frames} layout="none">
            {shot.kind === "hook" && <Hook ep={ep} />}
            {shot.kind === "map" && <PlaceCard place={place} narration={shot.narration} index={index} />}
            {shot.kind === "deal" && <Money amount={ep.amountDisplay || ""} />}
            {shot.kind === "take" && <Payoff text={ep.take || shot.narration} />}
            {shot.audio && <Audio src={staticFile(shot.audio)} trimBefore={Math.round((shot.audioOffsetSec ?? 0) * FPS)} />}
            <Captions words={sceneWords(shot as unknown as Episode["scenes"][number])} keywords={keywords} />
          </Sequence>
        );
      })}
    </Frame>
  );
};

const Hook: React.FC<{ ep: MoneyMapProps }> = ({ ep }) => (
  <div style={{ position: "absolute", left: 56, right: 56, top: 150, textAlign: "center" }}>
    <div style={{ display: "inline-block", background: C.money, color: "#04140C", fontFamily: MONO, fontWeight: 800, fontSize: 28, letterSpacing: 4, padding: "8px 18px", borderRadius: 8 }}>
      {ep.series || "MONEY MAP"}
    </div>
    <div style={{ marginTop: 22, fontFamily: FONT, fontWeight: 800, fontSize: 86, lineHeight: 0.92, letterSpacing: -2, color: "#F4F7FB", textShadow: "0 10px 40px rgba(0,0,0,0.7)" }}>
      {ep.hookText || ep.card}
    </div>
  </div>
);

const PlaceCard: React.FC<{ place?: Place; narration: string; index: number }> = ({ place, narration, index }) => {
  const swing = /^(Start in |Then look at |The pins run )/.test(narration);
  return (
    <div style={{ position: "absolute", left: 56, right: 56, top: 1180 }}>
      <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 26, letterSpacing: 3, color: C.money }}>
        {String(index + 1).padStart(2, "0")} · {(place?.name || "MAP").toUpperCase()}
      </div>
      <div style={{ marginTop: 12, fontFamily: FONT, fontWeight: 800, fontSize: swing ? 64 : 40, lineHeight: 1.05, letterSpacing: -1, color: "#F4F7FB" }}>
        {swing ? place?.name || narration : narration}
      </div>
    </div>
  );
};

const Money: React.FC<{ amount: string }> = ({ amount }) => (
  <div style={{ position: "absolute", left: 48, right: 48, top: 180, textAlign: "center" }}>
    <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 28, letterSpacing: 4, color: C.money }}>THE NUMBER</div>
    <div style={{ marginTop: 16, fontFamily: FONT, fontWeight: 800, fontSize: 92, lineHeight: 0.95, letterSpacing: -2, color: C.money, textShadow: "0 12px 40px rgba(0,0,0,0.65)" }}>
      {amount}
    </div>
  </div>
);

const Payoff: React.FC<{ text: string }> = ({ text }) => (
  <div style={{ position: "absolute", left: 64, right: 64, top: 1160, textAlign: "center" }}>
    <div style={{ fontFamily: FONT, fontWeight: 800, fontSize: 54, lineHeight: 1.08, letterSpacing: -1, color: "#F4F7FB" }}>{text}</div>
  </div>
);
