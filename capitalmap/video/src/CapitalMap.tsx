import React from "react";
import { Audio, Easing, Freeze, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { Captions } from "./Captions";
import { Frame } from "./Frame";
import { Globe } from "./Globe";
import { fitCamera, lerpLonLat, ll } from "./geo";
import { Broll } from "./scenes/Broll";
import { Chart, Deal, Hook, Take } from "./scenes/Overlays";
import { FPS } from "./theme";
import { edgeVolume } from "./seam";
import { hookCardAt, layout, sceneWords } from "./timing";
import { Episode, SceneKind, Word } from "./types";

const OVERLAY: Record<SceneKind, React.FC<{ ep: Episode; words: Word[] }> | null> = { hook: Hook, map: null, deal: Deal, chart: Chart, take: Take };

const ease = Easing.inOut(Easing.cubic);
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

// The first frames are the grid cover on Instagram/TikTok: show the hook once the headline card is in (frozen,
// silent), so the profile grid shows the headline instead of a bare map. 2 frames = 1/15 s, invisible in playback.
const COVER_FRAMES = 0;
const COVER_AT = Math.round(1.8 * FPS);

export const CapitalMap: React.FC<Episode> = (ep) => {
  const frame = useCurrentFrame();
  if (frame < COVER_FRAMES) {
    return (
      <Freeze frame={COVER_AT}>
        <Body ep={ep} silent />
      </Freeze>
    );
  }
  return <Body ep={ep} />;
};

const Body: React.FC<{ ep: Episode; silent?: boolean }> = ({ ep, silent }) => {
  const frame = useCurrentFrame();
  const { timed, total } = layout(ep);
  const route = ep.route && ep.route.length > 0 ? ep.route : null;
  const pins = route
    ? route.map((s) => ({ name: s.name, lead: false, city: s.city }))
    : ep.investors;
  const fit = fitCamera([ep.company.city, ...pins.map((i) => i.city)]);
  const home = ll(ep.company.city);
  const nameLead = ep.leadFrame === "name";

  // Where are we? Camera and dimming follow the scene, so the globe is one continuous shot.
  const cur = timed.find((t) => frame >= t.from && frame < t.from + t.frames) ?? timed[timed.length - 1];
  const local = (frame - cur.from) / cur.frames;
  const kind = cur.scene.kind;
  const mapT = timed.find((t) => t.scene.kind === "map");

  // Hook, phase 1 (until the proof comes in): full bleed. The camera is already moving at frame 1, punching in on
  // the company's city, and fills the whole frame, so the first thing a swiper sees is a live map, not a layout.
  // Phase 2: it eases back to the region in the top third, above the headline card. Map: it drops to centre frame and
  // the arcs draw. Deal/chart: dimmed behind the numbers. Take: pull back to the wide globe.
  const hookR = fit.R * 0.92;
  const hookCy = 440;
  let center = fit.center;
  let R = fit.R;
  let cy = 780;
  let dim = 0;
  let labels = 1;
  let callout = 0;
  if (kind === "hook" && nameLead) {
    // Location is not the story: hold the regional view so the famous name and the amount chip lead frame 0.
    R = hookR * (1 + 0.04 * local);
    cy = hookCy;
    center = fit.center;
  } else if (kind === "hook") {
    const f = frame - cur.from;
    const cardAt = hookCardAt(cur.frames);
    const closeR = Math.min(4200, Math.max(2600, fit.R * 4));
    const punch = interpolate(f, [0, 1.1 * FPS], [0.78, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
    const drift = 1 + 0.06 * (f / Math.max(1, cardAt));
    const back = interpolate(f, [cardAt - 4, cardAt + 0.7 * FPS], [0, 1], { ...clamp, easing: ease });
    const R1 = closeR * punch * drift;
    const R2 = hookR * (1 + 0.06 * local);
    R = Math.exp(interpolate(back, [0, 1], [Math.log(R1), Math.log(R2)]));
    center = lerpLonLat(home, fit.center, back);
    cy = interpolate(back, [0, 1], [960, hookCy]);
  } else if (kind === "map") {
    const z = interpolate(local, [0, 0.3], [0, 1], { ...clamp, easing: ease });
    R = Math.exp(interpolate(z, [0, 1], [Math.log(hookR * 1.06), Math.log(fit.R)]));
    cy = interpolate(z, [0, 1], [hookCy, 780]);
  } else if (kind === "deal") {
    // Dim fast: the deal card lands within half a second and must not sit on top of busy map labels.
    dim = interpolate(frame - cur.from, [0, 0.4 * FPS], [0, 0.78], clamp);
    labels = 1 - interpolate(frame - cur.from, [0, 0.4 * FPS], [0, 1], clamp);
    // With b-roll shots, only the deal card needs the dark map; under the footage box the map stays alive.
    const t = (frame - cur.from) / FPS;
    const shot = cur.scene.shots?.find((b) => t >= b.from && t < b.to);
    if (shot && shot.kind !== "card") {
      dim = 0.3;
      labels = 1;
    }
    callout = interpolate(local, [0.1, 0.2, 0.92, 1], [0, 1, 1, 0], clamp);
  } else if (kind === "chart") {
    dim = 0.9;
    labels = 0;
  } else if (kind === "take") {
    const z = interpolate(local, [0, 0.6], [0, 1], { ...clamp, easing: ease });
    center = lerpLonLat(fit.center, [home[0] - 20, home[1] * 0.6], z);
    R = Math.exp(interpolate(z, [0, 1], [Math.log(fit.R), Math.log(470)]));
    dim = 0.6;
    labels = 0;
  }

  // While the b-roll unit (card + footage box) is up, the globe rises into the top of the frame and tightens, so the
  // map stays visible above the unit, as on motionmedialabs.
  if (cur.scene.shots?.length) {
    const t = (frame - cur.from) / FPS;
    let box = 0;
    let a: number | null = null;
    const shots = cur.scene.shots;
    shots.forEach((b, k) => {
      if (b.kind === "image" && a === null) a = b.from;
      const endRun = b.kind === "image" && (k === shots.length - 1 || shots[k + 1].kind !== "image");
      if (endRun && a !== null) {
        const z = k === shots.length - 1 ? cur.frames / FPS : b.to;
        box = Math.max(box, Math.min(1, Math.max(0, Math.min((t - a) * FPS / 9, (z - t) * FPS / 9))));
        a = null;
      }
    });
    const e = ease(box);
    cy = cy + (470 - cy) * e;
    R = R * (1 + 0.25 * e);
    dim = dim * (1 - e) + 0.15 * e;
    labels = Math.max(labels, e);
  }

  // Red caption keywords: the company, its investors, their cities, the round.
  const keywords = [ep.company.name, ...pins.map((i) => i.name), ep.company.city.name, ...pins.map((i) => i.city.name), ep.deal.round]
    .flatMap((k) => k.split(/[\s,]+/))
    .filter((k) => k.length > 2 && !/^(the|and|of|series)$/i.test(k));

  // Arcs draw during the map scene, staggered, leads first; they stay drawn afterwards.
  const order = pins.map((inv, i) => ({ i, lead: inv.lead })).sort((a, b) => Number(b.lead) - Number(a.lead));
  const arcs = pins.map((_, i) => {
    if (!mapT) return 1;
    const rank = order.findIndex((o) => o.i === i);
    const n = Math.max(1, pins.length);
    const s = mapT.from + mapT.frames * (0.3 + (0.45 * rank) / n);
    return interpolate(frame, [s, s + 0.9 * FPS], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  });

  return (
    <Frame ep={ep}>
      <Globe center={center} R={R} cy={cy} company={ep.company} investors={pins} arcs={arcs} chain={!!route} labels={labels} callout={callout} layoutCam={{ center: fit.center, R: hookR, cy: hookCy }} pulse={frame} dim={dim} />
      {timed.map(({ scene, from, frames, index }) => {
        const O = OVERLAY[scene.kind];
        const last = index === timed.length - 1;
        return (
          <Sequence key={index} from={from} durationInFrames={last ? total - from : frames} layout="none">
            {scene.shots && scene.shots.length ? (
              scene.shots.map((b, k) => {
                const b0 = Math.round(b.from * FPS);
                const isLast = k === scene.shots!.length - 1;
                const b1 = isLast ? (last ? total - from : frames) : Math.round(b.to * FPS);
                return (
                  <Sequence key={k} from={b0} durationInFrames={Math.max(1, b1 - b0)} layout="none">
                    {b.kind === "image" ? <Broll beat={b} index={k} prev={scene.shots![k - 1]} next={scene.shots![k + 1]} words={sceneWords(scene)} source={ep.source} headline={ep.headline} /> : b.kind === "card" && O ? <O ep={ep} words={sceneWords(scene)} /> : null}
                  </Sequence>
                );
              })
            ) : (
              O && <O ep={ep} words={sceneWords(scene)} />
            )}
            {scene.audio && !silent && <Audio src={staticFile(scene.audio)} trimBefore={Math.round((scene.audioOffsetSec ?? 0) * FPS)} volume={(f) => edgeVolume(f, frames, index > 0)} />}
            {!silent && <Captions words={sceneWords(scene)} keywords={keywords} />}
          </Sequence>
        );
      })}
    </Frame>
  );
};
