import React from "react";
import { Audio, Easing, Freeze, Sequence, interpolate, staticFile, useCurrentFrame } from "remotion";
import { Captions } from "./Captions";
import { DrawnBeat } from "./scenes/DrawnBeat";
import { Frame } from "./Frame";
import { Music } from "./Music";
import { Globe } from "./Globe";
import { coverR, fitCamera, lerpLonLat, ll } from "./geo";
import { NEAR_R, WIDE, mapCamera, planTrips, screenOf } from "./camera";
import { Portal } from "./Portal";
import { hasMedia } from "./media";
import { Broll } from "./scenes/Broll";
import { Punch } from "./scenes/Punch";
import { Chart, Hook, Take } from "./scenes/Overlays";
import { DealPaper } from "./scenes/Paper";
import { FPS } from "./theme";
import { edgeVolume } from "./seam";
import { hookCardAt, layout, sceneWords } from "./timing";
import { cueVisuals, WriterBeat } from "./cues";
import { Beat, City, Episode, Landing, Scene, SceneKind, VisualBeat, Word } from "./types";
import { LookProvider, useLook } from "./look";

/** Drawings and quotes that go on the paper page (deal and take scenes). */
const paperBeats = (scene: Scene): Beat[] => (scene.shots || []).filter((b) => b.kind === "diagram" || (b.kind === "quote" && !!b.text));
/** How long the take stays on the paper: up to its question (its first card), or 0 when it has nothing drawn. */
const takePaperSec = (scene: Scene): number => {
  const paper = paperBeats(scene);
  if (scene.kind !== "take" || !paper.length) return 0;
  const lastPaper = Math.max(...paper.map((b) => b.from));
  const q = (scene.shots || []).find((b) => b.kind === "card" && b.from > lastPaper);
  return q ? q.from : Math.max(...paper.map((b) => b.to));
};

const OVERLAY: Record<SceneKind, React.FC<{ ep: Episode; words: Word[] }> | null> = { hook: Hook, map: null, deal: null, chart: Chart, take: Take };

const cityNamed = (ep: Episode, text: string): City => {
  const n = text.toLowerCase();
  const home = ep.company.city.name.toLowerCase().split(",")[0];
  if (home && n.includes(home.slice(0, Math.min(5, home.length)))) return ep.company.city;
  for (const inv of ep.investors) {
    const place = inv.city.name.toLowerCase().split(",")[0];
    if (n.includes(inv.name.toLowerCase().slice(0, 4)) || (place && n.includes(place))) return inv.city;
  }
  return ep.company.city;
};

/** One map event every few seconds, from the writer's list or from the word timings already on the episode. */
const visualBeats = (ep: Episode, timed: { scene: Scene; from: number }[]): VisualBeat[] => {
  const spoken: { text: string; at: number }[] = [];
  for (const row of timed) for (const w of sceneWords(row.scene)) spoken.push({ text: w.text, at: row.from / FPS + w.start });
  if (ep.visuals?.length) {
    // Each writer event lands on the word that says it (cues.ts); the silent preview uses estimated word times.
    const last = timed[timed.length - 1];
    const lastWords = last ? sceneWords(last.scene) : [];
    const end = last ? last.from / FPS + (lastWords.length ? lastWords[lastWords.length - 1].end : 0) : 0;
    return cueVisuals(ep.visuals as WriterBeat[], spoken, end).map((v) => ({ ...v, city: v.city || cityNamed(ep, v.place || v.text) }));
  }
  const words: { text: string; at: number }[] = [];
  for (const row of timed) for (const w of row.scene.words || []) words.push({ text: w.text, at: row.from / FPS + w.start });
  const out: VisualBeat[] = [];
  let next = 0.5;
  const cycle: VisualBeat["kind"][] = ["callout", "fill", "tag", "count"];
  for (const w of words) {
    if (w.at + 0.05 < next) continue;
    const numeric = /[$€£]|\d|million|billion/i.test(w.text);
    const kind = numeric ? "count" : cycle[out.length % cycle.length];
    const city = cityNamed(ep, w.text);
    const parsed = parseFloat(w.text.replace(/[^0-9.]/g, ""));
    out.push({
      at: w.at,
      kind,
      text: w.text.replace(/[.,;:]+$/, ""),
      place: city.name,
      city,
      value: kind === "count" ? (Number.isFinite(parsed) && parsed > 0 ? parsed : ep.deal.amountValue) : undefined,
    });
    next = w.at + 2.6;
  }
  return out;
};

const ease = Easing.inOut(Easing.cubic);

// The satellite runs dark and muted (as on the reference reels), so the raised countries, cards and footage carry the
// colour instead of a bright blue-and-green globe competing with them.
const GRADE = { sat: 0.72, gain: 0.6 };

/** Over the map, under every card: a dark fade at the top and bottom, a vignette, and a fine moving grain. The pastel
 * look uses its own deep green for the fades and a lighter hand, since its flat map is already dark. */
const Grade: React.FC<{ frame: number }> = ({ frame }) => {
  const L = useLook();
  const soft = L.name === "pastel";
  const rgb = soft ? "12,17,11" : "0,0,0";
  return (
    <>
      <div style={{ position: "absolute", inset: 0, background: `linear-gradient(180deg, rgba(${rgb},${soft ? 0.7 : 0.82}) 0%, rgba(${rgb},${soft ? 0.25 : 0.35}) 11%, rgba(${rgb},0) 22%, rgba(${rgb},0) 64%, rgba(${rgb},${soft ? 0.6 : 0.72}) 100%)` }} />
      <div style={{ position: "absolute", inset: 0, background: `radial-gradient(ellipse 80% 58% at 50% 42%, rgba(${rgb},0) 52%, rgba(${rgb},${soft ? 0.45 : 0.6}) 100%)` }} />
      <svg width={1080} height={1920} style={{ position: "absolute", inset: 0, opacity: soft ? 0.05 : 0.07, mixBlendMode: "overlay" }}>
        <filter id="grain">
          <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves={2} seed={frame % 8} stitchTiles="stitch" />
          <feColorMatrix type="saturate" values="0" />
        </filter>
        <rect width="100%" height="100%" filter="url(#grain)" />
      </svg>
    </>
  );
};
const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

// The first frames are the grid cover on Instagram/TikTok: show the hook once the headline card is in (frozen,
// silent), so the profile grid shows the headline instead of a bare map. 2 frames = 1/15 s, invisible in playback.
const COVER_FRAMES = 0;
const COVER_AT = Math.round(1.8 * FPS);

export const CapitalMap: React.FC<Episode> = (ep) => {
  const frame = useCurrentFrame();
  if (frame < COVER_FRAMES) {
    return (
      <LookProvider name={ep.look}>
        <Freeze frame={COVER_AT}>
          <Body ep={ep} silent />
        </Freeze>
      </LookProvider>
    );
  }
  return (
    <LookProvider name={ep.look}>
      <Body ep={ep} />
    </LookProvider>
  );
};

const Body: React.FC<{ ep: Episode; silent?: boolean }> = ({ ep, silent }) => {
  const frame = useCurrentFrame();
  const look = useLook();
  const { timed, total } = layout(ep);
  const route = ep.route && ep.route.length > 0 ? ep.route : null;
  const pins = route
    ? route.map((s) => ({ name: s.name, lead: false, city: s.city }))
    : ep.investors;
  const fit = fitCamera([ep.company.city, ...pins.map((i) => i.city)]);
  const home = ll(ep.company.city);
  const nameLead = ep.leadFrame === "name";
  // The region shot. When the investors are spread across the world (Freiburg, San Francisco, Singapore), the old
  // fit sat on a weighted middle of the ocean or on whichever country had the most investors: the US for a German
  // company. Then the region is the company's own country, and the map scene travels to the investors instead.
  const region = fit.spread > WIDE ? { center: home, R: Math.max(coverR(960) * 1.15, NEAR_R * 0.62) } : fit;

  // Where are we? Camera and dimming follow the scene, so the globe is one continuous shot.
  const cur = timed.find((t) => frame >= t.from && frame < t.from + t.frames) ?? timed[timed.length - 1];
  const local = (frame - cur.from) / cur.frames;
  const kind = cur.scene.kind;
  const mapT = timed.find((t) => t.scene.kind === "map");
  const trips = planTrips(ep.company.city, pins, mapT ? mapT.frames / FPS : 6, mapT ? sceneWords(mapT.scene) : []);

  // Full-screen visuals (the deal sheet, the chart): the map dives into the company's pin while an iris opens from
  // it, and surfaces again as the iris closes back into the pin. Map, visual, map, with no hard cut.
  const portals: [number, number][] = [];
  for (const row of timed) {
    // The take keeps the deal's page open while it reasons (Santi, Dec 11: "continue on the beige thing ... then we
    // can go to the question"): the same portal runs on until the question, so there is no close and reopen.
    if (row.scene.kind === "take" && takePaperSec(row.scene) > 0 && portals.length && portals[portals.length - 1][1] === row.from) {
      portals[portals.length - 1][1] = row.from + Math.round(takePaperSec(row.scene) * FPS);
      continue;
    }
    if (row.scene.kind !== "deal" && row.scene.kind !== "chart") continue;
    // A second deal scene (the backstory, then what it does) carries on the same page instead of closing the iris
    // and opening it again.
    if (row.scene.kind === "deal" && row.index > 0 && timed[row.index - 1].scene.kind === "deal" && portals.length && portals[portals.length - 1][1] === row.from) {
      portals[portals.length - 1][1] = row.from + row.frames;
      continue;
    }
    const shots = row.scene.shots;
    // The deal scene is paper from its first frame to its last: the receipt on top, the explanation drawn below.
    if (shots && shots.length && row.scene.kind !== "deal") {
      shots.forEach((b, k) => {
        if (b.kind !== "card") return;
        const b0 = row.from + Math.round(b.from * FPS);
        const b1 = k === shots.length - 1 ? row.from + row.frames : row.from + Math.round(b.to * FPS);
        portals.push([b0, b1]);
      });
    } else portals.push([row.from, row.from + row.frames]);
  }
  const portalAt = (f: number) => {
    for (const [a, b] of portals) {
      if (f < a || f >= b) continue;
      const open = interpolate(f, [a, a + 14], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
      const close = interpolate(f, [b - 12, b], [1, 0], { ...clamp, easing: Easing.in(Easing.cubic) });
      return { p: Math.min(open, close), a, b };
    }
    return null;
  };

  // Hook, phase 1 (until the proof comes in): full bleed. The camera is already moving at frame 1, punching in on
  // the company's city, and fills the whole frame, so the first thing a swiper sees is a live map, not a layout.
  // Phase 2: it eases back to the region in the top third, above the headline card. Map: it drops to centre frame and
  // travels to each group of investors, riding their arc home. Deal/chart: a dive into the pin. Take: pull back.
  // Holds only ever push in slowly; nothing wobbles.
  const hookR = region.R * 0.92;
  // The hook frames the company's own pin between the top banner and the headline card (y 300 to 690), so no tag
  // sits under the banner. Investor tags wait for the map scene, where the camera visits them one by one.
  const hookCy = 490;
  let center = region.center;
  let R = region.R;
  let cy = 780;
  let dim = 0;
  let labels = 1;
  let investorLabels = 1;
  let arcs: number[] = pins.map(() => (mapT && frame < mapT.from ? 0 : 1));
  if (kind === "hook" && nameLead) {
    // Location is not the story: hold the regional view so the famous name and the amount chip lead frame 0.
    R = hookR * (1 + 0.04 * local);
    cy = hookCy;
    center = home;
    investorLabels = 0;
  } else if (kind === "hook") {
    const f = frame - cur.from;
    const cardAt = hookCardAt(cur.frames);
    const closeR = Math.min(4200, Math.max(2600, region.R * 4));
    const punch = interpolate(f, [0, 1.1 * FPS], [0.78, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
    const drift = 1 + 0.06 * (f / Math.max(1, cardAt));
    const back = interpolate(f, [cardAt - 4, cardAt + 0.7 * FPS], [0, 1], { ...clamp, easing: ease });
    const R1 = closeR * punch * drift;
    const R2 = hookR * (1 + 0.06 * local);
    R = Math.exp(interpolate(back, [0, 1], [Math.log(R1), Math.log(R2)]));
    center = home;
    cy = interpolate(back, [0, 1], [960, hookCy]);
    labels = interpolate(f, [3 * FPS, 3 * FPS + 10], [0, 1], clamp);
    investorLabels = 0;
  } else if (kind === "map") {
    const z = interpolate(frame - cur.from, [0, 0.5 * FPS], [0, 1], { ...clamp, easing: ease });
    const restR = Math.exp(interpolate(z, [0, 1], [Math.log(hookR * 1.06), Math.log(region.R)]));
    cy = interpolate(z, [0, 1], [hookCy, 780]);
    // A slow push on the home shot between trips, so a held frame is never dead.
    const rest = { center: region.center, R: restR * (1 + 0.015 * local) };
    const cam = mapCamera((frame - cur.from) / FPS, ep.company.city, trips, rest, cy, pins.length);
    center = lerpLonLat(home, cam.shot.center, z);
    R = cam.shot.R;
    arcs = cam.arcs;
    investorLabels = z;
  } else if (kind === "deal") {
    R = region.R * 1.015;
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
  } else if (kind === "chart") {
    dim = 0.9;
    labels = 0;
  } else if (kind === "take") {
    const z = interpolate(local, [0, 0.6], [0, 1], { ...clamp, easing: ease });
    center = lerpLonLat(region.center, [home[0] - 20, home[1] * 0.6], z);
    R = Math.exp(interpolate(z, [0, 1], [Math.log(Math.max(region.R, coverR(780))), Math.log(coverR(780))]));
    dim = 0.6;
    labels = 0;
  }

  // While the b-roll unit (card + footage box) is up, the globe rises into the top of the frame and tightens, so the
  // map stays visible above the unit, as on motionmedialabs. It rises over half a second, not a third, and stays up
  // through a gap of under a second between boxes instead of bobbing down and up again.
  if (cur.scene.shots?.length && kind !== "deal") {
    const t = (frame - cur.from) / FPS;
    let box = 0;
    let a: number | null = null;
    const shots = cur.scene.shots;
    shots.forEach((b, k) => {
      if (b.kind === "image" && hasMedia(b) && a === null) a = b.from;
      const nextUp = shots[k + 1] && hasMedia(shots[k + 1]) || (shots[k + 2] && hasMedia(shots[k + 2]) && shots[k + 2].from - b.to < 1);
      const endRun = b.kind === "image" && hasMedia(b) && (k === shots.length - 1 || !nextUp);
      if (endRun && a !== null) {
        const z = k === shots.length - 1 ? cur.frames / FPS : b.to;
        box = Math.max(box, Math.min(1, Math.max(0, Math.min((t - a) * FPS / 15, (z - t) * FPS / 15))));
        a = null;
      }
    });
    const e = ease(box);
    cy = cy + (470 - cy) * e;
    R = R * (1 + 0.25 * e);
    dim = dim * (1 - e) + 0.15 * e;
    labels = Math.max(labels, e);
  }

  // The dive: while a full-screen visual opens, the camera pushes 2.4x into the company's pin, and pulls back out
  // as it closes. Under the visual the map is not dimmed, so the iris edge shows a live, vivid map.
  const portal = portalAt(frame);
  if (portal) {
    const dive = Math.pow(portal.p, 1.4);
    center = lerpLonLat(center, home, dive);
    R = R * Math.exp(Math.log(2.4) * dive);
    dim = dim * (1 - portal.p);
  }

  R = Math.max(R, coverR(cy)) * 1.03;
  const pinXY = screenOf(ep.company.city, center, R, cy);

  // Red caption keywords: the company, its investors, their cities, the round.
  const keywords = [ep.company.name, ...pins.map((i) => i.name), ep.company.city.name, ...pins.map((i) => i.city.name), ep.deal.round]
    .flatMap((k) => k.split(/[\s,]+/))
    .filter((k) => k.length > 2 && !/^(the|and|of|series)$/i.test(k));

  const landings: Landing[] = ep.landings?.length
    ? ep.landings
    : [
        { text: ep.company.name, place: ep.company.city.name, city: ep.company.city, at: 3.2 },
        ...pins.map((p, i) => ({ text: p.name, place: p.city.name, city: p.city, at: 3.2 + (i + 1) * 4 })),
        // A breakdown has no round: its format label ("A16Z PODCAST") is not a place event and sat on the channel's tag.
        ...(ep.format === "breakdown" ? [] : [{ text: `${ep.deal.amount} ${ep.deal.round}`.trim(), place: ep.company.city.name, city: ep.company.city, at: 3.2 + (pins.length + 1) * 4 }]),
      ];

  return (
    <Frame ep={ep}>
      <Music music={ep.music} />
      <Globe center={center} R={R} cy={cy} company={ep.company} investors={pins} arcs={arcs} chain={!!route} labels={labels} investorLabels={investorLabels} layoutCam={{ center: region.center, R: hookR, cy: hookCy }} pulse={frame} dim={dim} landings={landings} beats={visualBeats(ep, timed)} grade={GRADE} dimColor={look.dim} raised />
      <Grade frame={frame} />
      {timed.map(({ scene, from, frames, index }) => {
        const O = OVERLAY[scene.kind];
        const last = index === timed.length - 1;
        return (
          <Sequence key={index} from={from} durationInFrames={last ? total - from : frames} layout="none">
            {scene.kind === "deal" ? (
              portal ? (
                <Portal p={portal.p} x={pinXY[0]} y={pinXY[1]} paper>
                  <DealPaper ep={ep} words={sceneWords(scene)} shots={scene.shots} settled={index > 0 && timed[index - 1].scene.kind === "deal"} continues={!!timed[index + 1] && (timed[index + 1].scene.kind === "deal" || takePaperSec(timed[index + 1].scene) > 0)} />
                </Portal>
              ) : null
            ) : null}
            {scene.kind === "take" && takePaperSec(scene) > 0 && portal ? (
              <Sequence from={0} durationInFrames={Math.max(1, Math.round(takePaperSec(scene) * FPS))} layout="none">
                <Portal p={portal.p} x={pinXY[0]} y={pinXY[1]} paper>
                  <DealPaper ep={ep} words={sceneWords(scene)} shots={paperBeats(scene)} settled />
                </Portal>
              </Sequence>
            ) : null}
            {scene.kind === "deal" ? null : scene.shots && scene.shots.length ? (
              scene.shots.map((b, k) => {
                const b0 = Math.round(b.from * FPS);
                const isLast = k === scene.shots!.length - 1;
                const b1 = isLast ? (last ? total - from : frames) : Math.round(b.to * FPS);
                return (
                  <Sequence key={k} from={b0} durationInFrames={Math.max(1, b1 - b0)} layout="none">
                    {b.kind === "image" && hasMedia(b) ? <Broll beat={b} index={k} prev={scene.shots![k - 1]} next={scene.shots![k + 1]} words={sceneWords(scene)} source={ep.source} headline={ep.headline} /> : b.kind === "card" && O ? (portal && scene.kind === "chart" ? <Portal p={portal.p} x={pinXY[0]} y={pinXY[1]}><O ep={ep} words={sceneWords(scene)} /></Portal> : <O ep={ep} words={sceneWords(scene)} />) : null}
                  </Sequence>
                );
              })
            ) : (
              O && (portal && scene.kind === "chart" ? <Portal p={portal.p} x={pinXY[0]} y={pinXY[1]}><O ep={ep} words={sceneWords(scene)} /></Portal> : <O ep={ep} words={sceneWords(scene)} />)
            )}
            {scene.audio && !silent && <Audio src={staticFile(scene.audio)} trimBefore={Math.round((scene.audioOffsetSec ?? 0) * FPS)} volume={(f) => edgeVolume(f, frames, index > 0)} />}
            {!silent && (scene.cues ?? []).map((c, k) => (
              // A sound effect under Simon (score.py cues): it starts on its word and the scene's Sequence cuts it off.
              <Sequence key={`cue${k}`} from={Math.max(0, Math.round(c.at * FPS))} layout="none">
                <Audio src={staticFile(c.src)} volume={c.volume ?? 0.8} />
              </Sequence>
            ))}
            {(scene.shots ?? []).filter((b) => !!b.drawn).map((b, k) => {
              // An Opus 5.6 drawn beat over the page, in place of the template diagram (capmap/drawn.py; off by default).
              const n = Math.max(1, Math.round((b.to - b.from) * FPS));
              return (
                <Sequence key={`drawn${k}`} from={Math.round(b.from * FPS)} durationInFrames={n} layout="none">
                  <DrawnBeat src={b.drawn!} frames={n} />
                </Sequence>
              );
            })}
            {!silent && <Captions words={sceneWords(scene)} keywords={keywords} paper={(scene.kind === "deal" || scene.kind === "take") && !!portal && portal.p >= 0.95} hide={scene.kind === "take" || scene.kind === "deal" ? paperBeats(scene).filter((b) => b.kind === "quote").map((b) => [b.from - 0.05, b.to] as [number, number]) : []} />}
          </Sequence>
        );
      })}
      <Punch ep={ep} />
    </Frame>
  );
};
