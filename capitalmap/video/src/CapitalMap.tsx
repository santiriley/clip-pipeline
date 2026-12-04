import React from "react";
import { Audio, Easing, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { Captions } from "./Captions";
import { Frame } from "./Frame";
import { Globe } from "./Globe";
import { fitCamera, lerpLonLat, ll } from "./geo";
import { Chart, Deal, Hook, Take } from "./scenes/Overlays";
import { FPS } from "./theme";
import { layout, sceneWords } from "./timing";
import { Episode, SceneKind } from "./types";

const OVERLAY: Record<SceneKind, React.FC<{ ep: Episode }> | null> = { hook: Hook, map: null, deal: Deal, chart: Chart, take: Take };

const ease = Easing.inOut(Easing.cubic);
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

export const CapitalMap: React.FC<Episode> = (ep) => {
  const frame = useCurrentFrame();
  const { timed, total } = layout(ep);
  const fit = fitCamera([ep.company.city, ...ep.investors.map((i) => i.city)]);
  const home = ll(ep.company.city);

  // Where are we? Camera and dimming follow the scene, so the globe is one continuous shot.
  const cur = timed.find((t) => frame >= t.from && frame < t.from + t.frames) ?? timed[timed.length - 1];
  const local = (frame - cur.from) / cur.frames;
  const kind = cur.scene.kind;
  const mapT = timed.find((t) => t.scene.kind === "map");

  const wide = { center: [home[0] + 40 - (frame / FPS) * 4, home[1] * 0.6] as [number, number], R: 470 };
  let center = fit.center;
  let R = fit.R;
  let dim = 0;
  if (kind === "hook") {
    center = wide.center;
    R = wide.R;
    dim = 0.45;
  } else if (kind === "map") {
    const z = interpolate(local, [0, 0.35], [0, 1], { ...clamp, easing: ease });
    const startCenter: [number, number] = [home[0] + 40 - (cur.from / FPS) * 4, home[1] * 0.6];
    center = lerpLonLat(startCenter, fit.center, z);
    R = Math.exp(interpolate(z, [0, 1], [Math.log(470), Math.log(fit.R)]));
  } else if (kind === "deal") {
    dim = interpolate(local, [0, 0.15], [0, 0.72], clamp);
  } else if (kind === "chart") {
    dim = 0.9;
  } else if (kind === "take") {
    const z = interpolate(local, [0, 0.6], [0, 1], { ...clamp, easing: ease });
    center = lerpLonLat(fit.center, [home[0] - 20, home[1] * 0.6], z);
    R = Math.exp(interpolate(z, [0, 1], [Math.log(fit.R), Math.log(470)]));
    dim = 0.6;
  }

  // Arcs draw during the map scene, staggered, leads first; they stay drawn afterwards.
  const order = ep.investors.map((inv, i) => ({ i, lead: inv.lead })).sort((a, b) => Number(b.lead) - Number(a.lead));
  const arcs = ep.investors.map((_, i) => {
    if (!mapT) return 1;
    const rank = order.findIndex((o) => o.i === i);
    const n = Math.max(1, ep.investors.length);
    const s = mapT.from + mapT.frames * (0.3 + (0.45 * rank) / n);
    return interpolate(frame, [s, s + 0.9 * FPS], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  });

  return (
    <Frame ep={ep}>
      <Globe center={center} R={R} company={ep.company} investors={ep.investors} arcs={arcs} labels={kind === "map"} pulse={frame} dim={dim} />
      {timed.map(({ scene, from, frames, index }) => {
        const O = OVERLAY[scene.kind];
        const last = index === timed.length - 1;
        return (
          <Sequence key={index} from={from} durationInFrames={last ? total - from : frames} layout="none">
            {O && <O ep={ep} />}
            {scene.audio && <Audio src={staticFile(scene.audio)} trimBefore={Math.round((scene.audioOffsetSec ?? 0) * FPS)} />}
            <Captions words={sceneWords(scene)} />
          </Sequence>
        );
      })}
    </Frame>
  );
};
