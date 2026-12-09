import React from "react";
import { AbsoluteFill, Audio, Easing, Img, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Globe } from "./Globe";
import { lerpLonLat, ll } from "./geo";
import { C, FONT, FPS, MONO, SERIF } from "./theme";
import { ILLOS } from "./scenes/Illustrations";
import { layout } from "./timing";
import { City, Episode, Investor, Scene, Word } from "./types";

/**
 * Long-form (16:9, 10-25 min): one story told over the same satellite globe as the Shorts.
 *
 * What the big faceless channels do, and how this template answers it:
 * - Something new on screen every few seconds: the camera never stops (a slow drift), flies to each new company,
 *   panels and portraits come and go with the narration, list items land on the word that names them.
 * - Faces: a portrait card (free-licensed photos from Wikimedia Commons) whenever the narration is about a person.
 * - Big type a phone can read; logos next to names; brighter map colours.
 * - A music bed and quiet sound effects (synthesized in capmap/score.py, so nothing to license or get claimed).
 */

export const LW = 1920;
export const LH = 1080;

type Cam = { center: [number, number]; R: number };

export type Panel =
  | { type: "card"; kicker?: string; big: string; small?: string; center?: boolean }
  | { type: "counter"; kicker?: string; from: number; to: number; prefix?: string; suffix?: string; decimals?: number; label?: string; center?: boolean }
  | { type: "bars"; title: string; bars: { label: string; value: number; display: string; dim?: boolean }[]; note?: string; center?: boolean }
  | { type: "list"; kicker?: string; items: string[]; center?: boolean }
  | { type: "duo"; kicker?: string; items: { name: string; role: string }[]; center?: boolean }
  | { type: "brand"; next?: string; center?: boolean }
  /** Full-frame archive photo (Wikimedia, free licence) with a slow pan. Authoring gives wiki; longform.py fills image. */
  | { type: "photo"; wiki?: string; image?: string; caption?: string; credit?: string; pan?: "left" | "right" | "in"; center?: boolean }
  /** A period newspaper headline, rebuilt as type (never a scan). mark is highlighted as it's read. */
  | { type: "headline"; outlet: string; date: string; headline: string; deck?: string; mark?: string; center?: boolean }
  /** A memo or slide page; lines type in, line `mark` gets the highlighter. */
  | { type: "memo"; title: string; from?: string; lines: string[]; mark?: number; center?: boolean }
  /** A spoken line, revealed word by word, attributed (with the person's portrait when there is one). */
  | { type: "quote"; text: string; who: string; person?: string; center?: boolean }
  /** Big portrait panel: made automatically for a beat that is about people and has no other panel. */
  | { type: "person"; ids: string[]; center?: boolean }
  /** An animated house illustration (scenes/Illustrations.tsx), full frame, with an optional caption. */
  | { type: "illo"; scene: string; caption?: string; props?: Record<string, unknown>; center?: boolean };

/** House look for every photo: black-and-white, shadows lifted to navy, a faint green cast. One style for all sources. */
const Duo: React.FC<{ src: string; style: React.CSSProperties; imgStyle?: React.CSSProperties }> = ({ src, style, imgStyle }) => (
  <div style={{ position: "relative", overflow: "hidden", ...style }}>
    <Img src={staticFile(src)} style={{ width: "100%", height: "100%", objectFit: "cover", filter: "grayscale(1) contrast(1.15) brightness(0.98)", ...imgStyle }} />
    <div style={{ position: "absolute", inset: 0, background: "#0D3A66", mixBlendMode: "screen", opacity: 0.5 }} />
    <div style={{ position: "absolute", inset: 0, background: "#3DDC97", mixBlendMode: "multiply", opacity: 0.22 }} />
  </div>
);

/** Full-frame panels cover the globe; side panels push it left. */
const FULL = new Set(["photo", "headline", "memo", "quote", "illo"]);
const isFull = (pn?: Panel) => !!pn && (FULL.has(pn.type) || !!pn.center);

export type LongScene = Omit<Scene, "kind"> & {
  kind?: "scene";
  /** Opens a chapter with a full-frame title card. mood sets the music under the chapter (capmap/score.py). */
  chapter?: { n: number; title: string; year: string; mood?: string };
  /** The year the story is in, for the bottom timeline. Carried forward. */
  year?: number;
  /** Named camera from ep.cams. Carried forward. */
  cam?: string;
  /** Pin ids on the globe. Carried forward; new ones draw their arc in and the camera flies to them. */
  pins?: string[];
  /** Pin ids whose arcs break and fade during this scene (they are gone from the next one). */
  cut?: string[];
  /** 0..1 darken over the globe. Not carried forward. */
  dim?: number;
  /** false hides the pin tags for this scene (a crowded wide shot). */
  labels?: boolean;
  /** People the narration is about: portrait cards (ep.people ids). */
  people?: string[];
  panel?: Panel;
  /** Later visuals inside the same narration: each starts when the voice says `at` (a word or name). */
  beats?: { at: string; panel?: Panel; people?: string[] }[];
};

type Seg = { start: number; panel?: Panel; people: string[] };

/** A scene's visuals in order: the opening one, then each beat from the moment its word is spoken. */
const segments = (ep: LongEp, sc: LongScene, dur: number): Seg[] => {
  const withImg = (ids?: string[]) => (ids ?? []).filter((id) => ep.people?.[id]?.image);
  const make = (start: number, panel: Panel | undefined, people: string[]): Seg => {
    if (!panel && people.length) panel = { type: "person", ids: people.slice(0, 2) };
    return { start, panel, people };
  };
  const out: Seg[] = [make(0, sc.panel, withImg(sc.people))];
  let after = 0.4;
  (sc.beats ?? []).forEach((b, k, all) => {
    const at = spokenAt(b.at, sc.words, after) ?? spokenAt(b.at, sc.words, 0);
    let t = at !== null ? at - 0.15 : ((k + 1) / (all.length + 1)) * dur;
    t = Math.max(after, Math.min(dur - 1.2, t));
    after = t + 1.2;
    out.push(make(t, b.panel, withImg(b.people)));
  });
  return out;
};
const sideOf = (sg?: Seg) => !!sg?.panel && !isFull(sg.panel);

export type Person = { name: string; role?: string; image?: string; credit?: string };

export type LongEp = {
  id: string;
  format: "longform";
  title: string;
  /** The firm, drawn as the green home pin. */
  home: { name: string; city: City; logo?: string };
  pins: Record<string, { name: string; city: City; site?: string; logo?: string }>;
  people?: Record<string, Person & { wiki?: string }>;
  cams: Record<string, Cam>;
  /** Timeline range for the bottom bar, e.g. [1972, 2026]. */
  years?: [number, number];
  music?: string;
  sfx?: { whoosh?: string; hit?: string; tick?: string };
  scenes: LongScene[];
};

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = Easing.inOut(Easing.cubic);
const GCY = 960; // the globe's centre inside its 1080x1920 drawing space
const CHAPTER_SEC = 3.2;
const PANEL_X = 980; // side panels start here; the globe moves left to make room
const STREET_R = 9000; // closer than this the map is a flat street map

/** Resolve carried-forward state for every scene, including where the camera looks. */
const resolve = (ep: LongEp) => {
  let cam = Object.keys(ep.cams)[0];
  let pins: string[] = [];
  let year = ep.years?.[0] ?? 0;
  let focus: [number, number] | null = null;
  return ep.scenes.map((s, i) => {
    const prevPins = pins;
    const camChanged = !!s.cam && s.cam !== cam;
    if (s.cam) cam = s.cam;
    if (s.pins) pins = s.pins;
    if (s.year) year = s.year;
    const base = ep.cams[cam];
    const fresh = pins.filter((id) => !prevPins.includes(id) || i === 0);
    if (camChanged) focus = null;
    // On a street map, fly toward the newest company: most of the way from home to it, so both stay in frame.
    if (base.R >= STREET_R && fresh.length && s.labels !== false) {
      const c = ll(ep.pins[fresh[fresh.length - 1]].city);
      const h = ll(ep.home.city);
      focus = [h[0] + (c[0] - h[0]) * 0.6, h[1] + (c[1] - h[1]) * 0.6];
    }
    const view: Cam = { center: focus ?? base.center, R: base.R * (focus ? 1.15 : 1) };
    return { cam, view, pins, fresh, prevPins, year, panel: !!s.panel && !s.panel.center };
  });
};

export const Longform: React.FC<LongEp> = (ep) => {
  const frame = useCurrentFrame();
  const { timed, total } = layout(ep as unknown as Episode);
  const st = resolve(ep);
  const idx = Math.max(0, timed.findIndex((t) => frame >= t.from && frame < t.from + t.frames));
  const i = idx < 0 ? timed.length - 1 : idx;
  const cur = timed[i];
  const sc = ep.scenes[i];
  const s = st[i];
  const p = i > 0 ? st[i - 1] : s;
  const sec = (frame - cur.from) / FPS;
  // Camera moves after a chapter card has had its moment, otherwise straight away.
  const camStart = sc.chapter ? CHAPTER_SEC - 0.6 : 0;
  const z = interpolate(sec, [camStart, camStart + 2.4], [0, 1], { ...clamp, easing: ease });
  const a = p.view;
  const b = s.view;
  // The camera never stops: a slow breathing push and a small sideways drift on top of every shot.
  const t = frame / FPS;
  const breathe = 1 + 0.035 * Math.sin((2 * Math.PI * t) / 23);
  let R = Math.exp(interpolate(z, [0, 1], [Math.log(a.R), Math.log(b.R)])) * breathe;
  const drift = (25 / R) * (180 / Math.PI);
  const c0 = lerpLonLat(a.center, b.center, z);
  const center: [number, number] = [c0[0] + drift * Math.sin((2 * Math.PI * t) / 31), c0[1] + drift * 0.6 * Math.cos((2 * Math.PI * t) / 37)];
  R = Math.max(300, R);

  // Globe slides left while a side panel is up; each beat can move it.
  const segsOf = (k: number) => segments(ep, ep.scenes[k], timed[k].frames / FPS);
  const segs = segsOf(i);
  let si = 0;
  segs.forEach((g, k) => { if (sec >= g.start) si = k; });
  const prevSide = si > 0 ? sideOf(segs[si - 1]) : i > 0 ? sideOf(segsOf(i - 1).slice(-1)[0]) : false;
  const slide = interpolate(sec - segs[si].start, [0, 0.8], [prevSide ? 1 : 0, sideOf(segs[si]) ? 1 : 0], { ...clamp, easing: ease });
  const gcx = interpolate(slide, [0, 1], [LW / 2, 500]);
  const tagMax = interpolate(slide, [0, 1], [LW, PANEL_X - 10]);

  // Pins: the scene's set. New ones draw their arc in, staggered; cut ones shrink away.
  const ids = s.pins;
  const investors: Investor[] = ids.map((id) => ({ name: ep.pins[id].name, city: ep.pins[id].city, lead: false }));
  const arcs = ids.map((id) => {
    if (sc.cut?.includes(id)) return interpolate(sec, [1.2, 3], [1, 0], { ...clamp, easing: ease });
    const k = s.fresh.indexOf(id);
    if (k < 0) return 1;
    const t0 = camStart + 1.4 + k * 0.35;
    return interpolate(sec, [t0, t0 + 1.1], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  });
  // Tags hide under a centred panel or where a scene asks (crowded wide shots).
  const showTags = (x: LongScene | undefined) => !!x && x.labels !== false && !x.panel?.center;
  const labels = interpolate(sec, [0, 0.6], [i > 0 && showTags(ep.scenes[i - 1]) ? 1 : 0, showTags(sc) ? 1 : 0], clamp);
  const prevDim = i > 0 ? ep.scenes[i - 1].dim ?? 0 : 1;
  const dim = interpolate(sec, [0, 1], [prevDim, sc.dim ?? 0], clamp);
  const street = interpolate(R, [3000, STREET_R], [0, 1], clamp);

  return (
    <AbsoluteFill style={{ background: "radial-gradient(90% 90% at 50% 50%, #0C1A2E 0%, #03060B 75%)", overflow: "hidden" }}>
      <div style={{ position: "absolute", left: 0, top: LH / 2 - GCY, width: LW, height: 1920 }}>
        <Globe
          center={center}
          R={R}
          cy={GCY}
          width={LW}
          cx={gcx}
          tagMax={tagMax}
          flags={R < 2500}
          groupRad={0.0003}
          vector={street}
          tint={interpolate(street, [0, 1], [0.34, 0.08])}
          company={{ ...ep.home, what: "" }}
          investors={investors}
          arcs={arcs}
          labels={labels}
          layoutCam={{ center: b.center, R: b.R, cy: GCY }}
          pulse={frame}
          outward
        />
      </div>
      {/* A soft vignette pulls the eye to the middle and makes the type pop. */}
      <AbsoluteFill style={{ background: "radial-gradient(75% 75% at 50% 50%, rgba(0,0,0,0) 55%, rgba(0,0,0,0.55) 100%)" }} />
      {dim > 0 && <AbsoluteFill style={{ background: C.bg0, opacity: dim * 0.92 }} />}
      <Timeline ep={ep} year={interpolate(sec, [0, 1.2], [p.year, s.year], { ...clamp, easing: ease })} />
      <Brand />
      {ep.music && <Audio src={staticFile(ep.music)} volume={0.55} />}
      {timed.map(({ from, frames, index }) => {
        const scene = ep.scenes[index];
        const last = index === timed.length - 1;
        const delay = scene.chapter ? CHAPTER_SEC : 0.5;
        const dur = last ? total - from : frames;
        const sg = segments(ep, scene, frames / FPS);
        const freshLogo = st[index].fresh.map((id) => ep.pins[id]).find((pin) => pin?.logo);
        return (
          <Sequence key={index} from={from} durationInFrames={dur} layout="none">
            {sg.map((g, k) => {
              const a0 = k === 0 ? 0 : Math.round(g.start * FPS);
              const a1 = k < sg.length - 1 ? Math.round(sg[k + 1].start * FPS) : dur;
              const people = g.people.map((id) => ep.people![id]);
              const words = (scene.words ?? []).map((w) => ({ ...w, start: w.start - a0 / FPS, end: w.end - a0 / FPS }));
              const d = k === 0 ? delay : 0.1;
              return (
                <Sequence key={k} from={a0} durationInFrames={Math.max(1, a1 - a0)} layout="none">
                  {people.length > 0 && g.panel && g.panel.type !== "person" && !isFull(g.panel) && <Portraits people={people} delay={d - 0.2} />}
                  {k === 0 && !people.length && freshLogo && !isFull(g.panel) && <LogoCallout name={freshLogo.name} logo={freshLogo.logo!} delay={delay + 1.2} />}
                  {g.panel && <PanelView ep={ep} panel={g.panel} delay={d} words={words} />}
                </Sequence>
              );
            })}
            {scene.chapter && <ChapterCard {...scene.chapter} />}
            <Sfx ep={ep} scene={scene} delay={delay} />
            {scene.audio && <Audio src={staticFile(scene.audio)} trimBefore={Math.round((scene.audioOffsetSec ?? 0) * FPS)} />}
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};

/** Quiet effects: a whoosh under chapter cards, a tick as a panel lands, a soft hit when a counter finishes. */
const Sfx: React.FC<{ ep: LongEp; scene: LongScene; delay: number }> = ({ ep, scene, delay }) => {
  const fx = ep.sfx;
  if (!fx) return null;
  const at = (sec: number) => Math.max(0, Math.round(sec * FPS));
  return (
    <>
      {scene.chapter && fx.whoosh && <Audio src={staticFile(fx.whoosh)} volume={0.45} />}
      {scene.panel && fx.tick && scene.panel.type !== "brand" && (
        <Sequence from={at(delay)} layout="none">
          <Audio src={staticFile(fx.tick)} volume={0.35} />
        </Sequence>
      )}
      {scene.panel?.type === "counter" && fx.hit && (
        <Sequence from={at(delay) + 6 + Math.round(2.2 * FPS) - 4} layout="none">
          <Audio src={staticFile(fx.hit)} volume={0.4} />
        </Sequence>
      )}
    </>
  );
};

/** The Latitude mark: a flat disc in five bands, the middle one green and running out past the right edge. */
export const LatMark: React.FC<{ size: number }> = ({ size }) => {
  const id = `lat${size}`;
  const band = 100 / 5;
  return (
    <svg width={size * 1.25} height={size} viewBox="0 0 125 100">
      <defs>
        <clipPath id={id}>
          <circle cx={50} cy={50} r={50} />
        </clipPath>
      </defs>
      <g clipPath={`url(#${id})`}>
        {[0, 1, 3, 4].map((k) => (
          <rect key={k} x={0} y={k * band + 2} width={100} height={band - 4} fill={C.text} />
        ))}
      </g>
      <rect x={0} y={2 * band + 2} width={125} height={band - 4} fill={C.money} />
    </svg>
  );
};

const Brand: React.FC = () => (
  <div style={{ position: "absolute", right: 48, top: 40, fontFamily: MONO, fontWeight: 800, fontSize: 22, letterSpacing: 5, color: C.text, opacity: 0.7, display: "flex", alignItems: "center", gap: 14 }}>
    <LatMark size={30} />
    CAPITAL MAP
  </div>
);

const Timeline: React.FC<{ ep: LongEp; year: number }> = ({ ep, year }) => {
  if (!ep.years) return null;
  const [y0, y1] = ep.years;
  const x0 = 140;
  const x1 = LW - 140;
  const x = x0 + ((Math.max(y0, Math.min(y1, year)) - y0) / (y1 - y0)) * (x1 - x0);
  const ticks: number[] = [];
  for (let y = Math.ceil(y0 / 10) * 10; y <= y1; y += 10) ticks.push(y);
  return (
    <svg width={LW} height={90} style={{ position: "absolute", left: 0, bottom: 0 }}>
      <line x1={x0} x2={x1} y1={50} y2={50} stroke={C.muted} strokeOpacity={0.35} strokeWidth={2} />
      <line x1={x0} x2={x} y1={50} y2={50} stroke={C.money} strokeWidth={4} />
      {ticks.map((tk) => {
        const tx = x0 + ((tk - y0) / (y1 - y0)) * (x1 - x0);
        return (
          <g key={tk}>
            <line x1={tx} x2={tx} y1={44} y2={56} stroke={C.muted} strokeOpacity={0.5} strokeWidth={2} />
            <text x={tx} y={80} textAnchor="middle" fontFamily={MONO} fontSize={17} fill={C.muted} opacity={0.75}>{tk}</text>
          </g>
        );
      })}
      <circle cx={x} cy={50} r={10} fill={C.money} />
      <text x={x} y={30} textAnchor="middle" fontFamily={MONO} fontWeight={800} fontSize={26} fill={C.text}>{Math.round(year)}</text>
    </svg>
  );
};

const ChapterCard: React.FC<{ n: number; title: string; year: string }> = ({ n, title, year }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const op = interpolate(f, [0, 8, CHAPTER_SEC * fps - 14, CHAPTER_SEC * fps], [0, 1, 1, 0], clamp);
  const s = spring({ frame: f - 4, fps, config: { damping: 18, stiffness: 120 } });
  const bar = interpolate(f, [6, 26], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  return (
    <AbsoluteFill style={{ background: "rgba(3,6,11,0.88)", opacity: op, justifyContent: "center", alignItems: "center", fontFamily: FONT, color: C.text }}>
      <div style={{ textAlign: "center", transform: `translateY(${(1 - s) * 30}px) scale(${0.96 + 0.04 * s})` }}>
        <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 34, letterSpacing: 8, color: C.money }}>
          {n > 0 ? `CHAPTER ${n}` : "PROLOGUE"} · {year.toUpperCase()}
        </div>
        <div style={{ margin: "24px auto 0", width: 560 * bar, height: 5, background: C.money }} />
        <div style={{ margin: "30px auto 0", maxWidth: 1600, fontWeight: 900, fontSize: title.length > 22 ? 112 : 140, letterSpacing: -3, lineHeight: 1 }}>{title.toUpperCase()}</div>
      </div>
    </AbsoluteFill>
  );
};

/** Newsroom-style portrait cards, top left over the map, with a slow push-in. */
const Portraits: React.FC<{ people: Person[]; delay: number }> = ({ people, delay }) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const shown = people.slice(0, 2);
  const w = shown.length > 1 ? 290 : 360;
  const h = Math.round(w * 1.22);
  return (
    <div style={{ position: "absolute", left: 60, top: 80, display: "flex", gap: 26 }}>
      {shown.map((pp, k) => {
        const tt = f - (delay + k * 0.4) * fps;
        const s = spring({ frame: tt, fps, config: { damping: 15, stiffness: 120 } });
        const out = interpolate(f, [durationInFrames - 10, durationInFrames], [1, 0], clamp);
        const zoom = 1.02 + 0.08 * (f / Math.max(1, durationInFrames));
        return (
          <div key={k} style={{ opacity: Math.max(0, Math.min(1, s * 1.4)) * out, transform: `translateY(${(1 - s) * 40}px)`, filter: "drop-shadow(0 10px 24px rgba(0,0,0,0.7))" }}>
            <div style={{ width: w, height: h, overflow: "hidden", border: "6px solid #F4F4F0", background: "#111" }}>
              <Img src={staticFile(pp.image!)} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "50% 22%", transform: `scale(${zoom})` }} />
            </div>
            <div style={{ display: "inline-block", marginTop: -2, background: "#0A0A0A", borderLeft: `8px solid ${C.money}`, padding: "8px 16px", fontFamily: MONO, fontWeight: 800, fontSize: 28, color: "#FFF", letterSpacing: 1 }}>
              {pp.name.toUpperCase()}
            </div>
            {pp.credit && <div style={{ marginTop: 4, fontFamily: MONO, fontSize: 13, color: "#FFFFFF", opacity: 0.55, maxWidth: w }}>{pp.credit}</div>}
          </div>
        );
      })}
    </div>
  );
};

/** A company's logo in a white tile with its name, top left, when its pin first lands. */
const LogoCallout: React.FC<{ name: string; logo: string; delay: number }> = ({ name, logo, delay }) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const s = spring({ frame: f - delay * fps, fps, config: { damping: 15, stiffness: 140 } });
  const out = interpolate(f, [durationInFrames - 10, durationInFrames], [1, 0], clamp);
  return (
    <div style={{ position: "absolute", left: 60, top: 80, opacity: Math.max(0, Math.min(1, s * 1.4)) * out, transform: `scale(${0.85 + 0.15 * s})`, transformOrigin: "left top", filter: "drop-shadow(0 10px 24px rgba(0,0,0,0.7))" }}>
      <div style={{ width: 230, height: 230, background: "#FFFFFF", borderRadius: 28, display: "flex", alignItems: "center", justifyContent: "center" }}>
        <Img src={staticFile(logo)} style={{ width: 170, height: 170, objectFit: "contain" }} />
      </div>
      <div style={{ display: "inline-block", marginTop: 12, background: "#0A0A0A", borderLeft: `8px solid ${C.money}`, padding: "8px 16px", fontFamily: MONO, fontWeight: 800, fontSize: 30, color: "#FFF" }}>
        {name.toUpperCase()}
      </div>
    </div>
  );
};

const fmt = (v: number, d = 0) => v.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });
const norm = (x: string) => x.toLowerCase().replace(/[^a-z0-9]/g, "");

/** When (seconds into the scene) the narration says an item: its first word, matched against the word timings. */
const spokenAt = (item: string, words: Word[] | undefined, after: number): number | null => {
  if (!words?.length) return null;
  const key = norm(item.split(/[\s(,+]+/)[0]);
  if (key.length < 2) return null;
  const w = words.find((x) => x.start >= after - 0.05 && norm(x.text).startsWith(key));
  return w ? w.start : null;
};

const PanelView: React.FC<{ ep: LongEp; panel: Panel; delay: number; words?: Word[] }> = ({ ep, panel, delay, words }) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const t = f - delay * fps;
  const s = spring({ frame: t, fps, config: { damping: 16, stiffness: 120 } });
  const out = interpolate(f, [durationInFrames - 10, durationInFrames], [1, 0], clamp);
  const box: React.CSSProperties = panel.center
    ? { position: "absolute", left: 200, right: 200, top: 0, bottom: 100, display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "center", textAlign: "center" }
    : { position: "absolute", left: PANEL_X, right: 80, top: 0, bottom: 100, display: "flex", flexDirection: "column", justifyContent: "center" };
  const shade: React.CSSProperties = { textShadow: "0 4px 18px rgba(0,0,0,0.8)" };
  const wrap = (children: React.ReactNode) => (
    <div style={{ ...box, ...shade, fontFamily: FONT, color: C.text, opacity: Math.max(0, Math.min(1, s * 1.3)) * out, transform: `translateY(${(1 - s) * 40}px)` }}>{children}</div>
  );
  const kicker = (k?: string) =>
    k ? <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 32, letterSpacing: 5, color: C.money, marginBottom: 20 }}>{k}</div> : null;
  const logoOf = (name: string) => {
    const n = norm(name);
    return Object.values(ep.pins).find((pin) => n === norm(pin.name) || n.startsWith(norm(pin.name).slice(0, 5)))?.logo;
  };

  if (panel.type === "card") {
    const len = panel.big.length;
    return wrap(
      <>
        {kicker(panel.kicker)}
        <div style={{ fontWeight: 900, fontSize: panel.center ? (len > 30 ? 110 : 150) : len > 30 ? 82 : len > 18 ? 104 : 128, lineHeight: 1.0, letterSpacing: -2.5 }}>{panel.big}</div>
        {panel.small && <div style={{ marginTop: 24, fontWeight: 600, fontSize: 40, lineHeight: 1.28, color: "#C9D6E6" }}>{panel.small}</div>}
      </>,
    );
  }
  if (panel.type === "counter") {
    const v = interpolate(t, [6, 6 + 2.2 * fps], [panel.from, panel.to], { ...clamp, easing: Easing.out(Easing.cubic) });
    const txt = `${panel.prefix ?? ""}${fmt(v, panel.decimals ?? 0)}${panel.suffix ?? ""}`;
    const size = panel.center ? 240 : Math.min(230, Math.floor(820 / Math.max(4, txt.length * 0.58)));
    return wrap(
      <>
        {kicker(panel.kicker)}
        <div style={{ fontWeight: 900, fontSize: size, lineHeight: 1, letterSpacing: -6, color: C.money, fontVariantNumeric: "tabular-nums" }}>{txt}</div>
        {panel.label && <div style={{ marginTop: 22, fontWeight: 700, fontSize: 42, color: "#C9D6E6" }}>{panel.label}</div>}
      </>,
    );
  }
  if (panel.type === "bars") {
    const max = Math.max(...panel.bars.map((b) => b.value));
    return wrap(
      <>
        <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 32, letterSpacing: 5, color: C.money, marginBottom: 30 }}>{panel.title}</div>
        {panel.bars.map((b, k) => {
          const g = interpolate(t, [8 + k * 8, 8 + k * 8 + 32], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
          // Square-root scale so a $3M bar is still visible next to a $56B one; the labels carry the real numbers.
          const w = Math.max(0.015, Math.sqrt(b.value / max));
          return (
            <div key={k} style={{ marginBottom: 26 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", gap: 20 }}>
                <span style={{ fontSize: 38, fontWeight: 800 }}>{b.label}</span>
                <span style={{ fontSize: 56, fontWeight: 900, color: b.dim ? "#AFC0D6" : C.money, opacity: g }}>{b.display}</span>
              </div>
              <div style={{ marginTop: 10, height: 30, background: "rgba(143,166,194,0.16)", borderRadius: 5 }}>
                <div style={{ width: `${w * g * 100}%`, height: "100%", background: b.dim ? "#8FA6C2" : C.money, borderRadius: 5 }} />
              </div>
            </div>
          );
        })}
        {panel.note && <div style={{ marginTop: 8, fontFamily: MONO, fontSize: 20, color: C.muted }}>{panel.note}</div>}
      </>,
    );
  }
  if (panel.type === "list") {
    // Each item lands as the narration says it; items the voice doesn't name are staggered.
    const span = Math.max(1, durationInFrames * 0.7 - delay * fps);
    let after = delay - 0.3;
    const times = panel.items.map((it, k) => {
      const w = spokenAt(it, words, after);
      if (w !== null) after = w;
      return w !== null ? w * fps - 3 : delay * fps + (k / panel.items.length) * span;
    });
    const big = panel.items.length <= 6;
    return wrap(
      <>
        {kicker(panel.kicker)}
        <div style={{ display: "flex", flexWrap: "wrap", gap: "16px 18px", justifyContent: panel.center ? "center" : "flex-start", maxWidth: panel.center ? 1400 : undefined }}>
          {panel.items.map((it, k) => {
            const o = interpolate(f - times[k], [0, 7], [0, 1], clamp);
            const logo = logoOf(it);
            return (
              <span key={k} style={{ opacity: o, transform: `scale(${0.85 + 0.15 * o})`, display: "inline-flex", alignItems: "center", gap: 14, background: "#F4F4F0", color: "#0A0A0A", fontFamily: MONO, fontWeight: 800, fontSize: big ? 50 : 40, padding: big ? "12px 26px" : "10px 20px", letterSpacing: 1, textShadow: "none" }}>
                {logo && <Img src={staticFile(logo)} style={{ width: big ? 50 : 40, height: big ? 50 : 40, objectFit: "contain" }} />}
                {it.toUpperCase()}
              </span>
            );
          })}
        </div>
      </>,
    );
  }
  if (panel.type === "duo") {
    return wrap(
      <>
        {kicker(panel.kicker)}
        <div style={{ display: "flex", flexDirection: "column", gap: 30 }}>
          {panel.items.map((it, k) => {
            const o = interpolate(t, [k * 12, k * 12 + 12], [0, 1], clamp);
            const logo = logoOf(it.name);
            return (
              <div key={k} style={{ opacity: o, borderLeft: `10px solid ${C.money}`, paddingLeft: 28, display: "flex", alignItems: "center", gap: 24 }}>
                {logo && (
                  <div style={{ width: 110, height: 110, background: "#FFF", borderRadius: 18, display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0 }}>
                    <Img src={staticFile(logo)} style={{ width: 80, height: 80, objectFit: "contain" }} />
                  </div>
                )}
                <div>
                  <div style={{ fontWeight: 900, fontSize: 80, letterSpacing: -2, lineHeight: 1 }}>{it.name}</div>
                  <div style={{ marginTop: 8, fontWeight: 600, fontSize: 38, color: "#C9D6E6" }}>{it.role}</div>
                </div>
              </div>
            );
          })}
        </div>
      </>,
    );
  }
  if (panel.type === "person") {
    const ppl = panel.ids.map((id) => ep.people?.[id]).filter((x): x is Person => !!x && !!x.image);
    const two = ppl.length > 1;
    const w = two ? 400 : 560;
    const h = Math.round(w * (two ? 1.3 : 1.2));
    const zoom = 1.03 + 0.1 * (f / Math.max(1, durationInFrames));
    return (
      <div style={{ position: "absolute", left: PANEL_X - 20, right: 60, top: 0, bottom: 110, display: "flex", gap: 30, alignItems: "center", justifyContent: "center" }}>
        {ppl.map((pp, k) => {
          const sk = spring({ frame: t - k * 8, fps, config: { damping: 15, stiffness: 110 } });
          return (
            <div key={k} style={{ opacity: Math.max(0, Math.min(1, sk * 1.4)) * out, transform: `translateX(${(1 - sk) * 120}px)`, filter: "drop-shadow(0 16px 34px rgba(0,0,0,0.75))" }}>
              <Duo src={pp.image!} style={{ width: w, height: h, border: "7px solid #F4F4F0", background: "#111" }}
                imgStyle={{ objectPosition: "50% 22%", transform: `scale(${zoom}) translateX(${(k ? -1 : 1) * 8 * (f / Math.max(1, durationInFrames))}px)` }} />
              <div style={{ marginTop: -46, marginLeft: -22, position: "relative", display: "inline-block", background: "#0A0A0A", borderLeft: `10px solid ${C.money}`, padding: "12px 22px" }}>
                <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: two ? 34 : 44, color: "#FFF", letterSpacing: 1 }}>{pp.name.toUpperCase()}</div>
                {pp.role && <div style={{ fontFamily: FONT, fontWeight: 600, fontSize: two ? 24 : 30, color: "#C9D6E6", marginTop: 4 }}>{pp.role}</div>}
              </div>
              {pp.credit && <div style={{ marginTop: 6, fontFamily: MONO, fontSize: 13, color: "#FFF", opacity: 0.5, maxWidth: w }}>{pp.credit}</div>}
            </div>
          );
        })}
      </div>
    );
  }
  if (panel.type === "illo") {
    const Scene = ILLOS[panel.scene];
    if (!Scene) return null;
    return (
      <AbsoluteFill style={{ opacity: interpolate(f, [0, 10], [0, 1], clamp) * out }}>
        <Scene {...(panel.props ?? {})} />
        {panel.caption && (
          <div style={{ position: "absolute", left: 90, bottom: 120, background: "#0A0A0A", borderLeft: `10px solid ${C.money}`, padding: "14px 26px", fontFamily: MONO, fontWeight: 800, fontSize: 40, color: "#FFF", letterSpacing: 1, opacity: interpolate(t, [6, 16], [0, 1], clamp) }}>
            {panel.caption.toUpperCase()}
          </div>
        )}
      </AbsoluteFill>
    );
  }
  if (panel.type === "photo") {
    if (!panel.image) return null;
    const k = f / Math.max(1, durationInFrames);
    const sc0 = panel.pan === "in" ? 1.04 + 0.14 * k : 1.12;
    const dx = panel.pan === "left" ? 40 - 80 * k : panel.pan === "right" ? -40 + 80 * k : 0;
    const fade = interpolate(f, [0, 10], [0, 1], clamp) * out;
    return (
      <AbsoluteFill style={{ opacity: fade, background: "#000" }}>
        <Duo src={panel.image} style={{ width: "100%", height: "100%" }} imgStyle={{ transform: `scale(${sc0}) translateX(${dx}px)` }} />
        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(0,0,0,0) 55%, rgba(0,0,0,0.75) 100%)" }} />
        {panel.caption && (
          <div style={{ position: "absolute", left: 90, bottom: 120, background: "#0A0A0A", borderLeft: `10px solid ${C.money}`, padding: "14px 26px", fontFamily: MONO, fontWeight: 800, fontSize: 40, color: "#FFF", letterSpacing: 1, opacity: interpolate(t, [6, 16], [0, 1], clamp) }}>
            {panel.caption.toUpperCase()}
          </div>
        )}
        {panel.credit && <div style={{ position: "absolute", right: 40, bottom: 24, fontFamily: MONO, fontSize: 14, color: "#FFF", opacity: 0.55 }}>{panel.credit}</div>}
      </AbsoluteFill>
    );
  }
  const backdrop = (children: React.ReactNode) => (
    <AbsoluteFill style={{ background: "rgba(4,7,12,0.94)", opacity: interpolate(f, [0, 8], [0, 1], clamp) * out, display: "flex", alignItems: "center", justifyContent: "center" }}>{children}</AbsoluteFill>
  );
  if (panel.type === "headline") {
    const push = 1 + 0.05 * (f / Math.max(1, durationInFrames));
    const hl = interpolate(t, [1.0 * fps, 1.8 * fps], [0, 100], { ...clamp, easing: ease });
    const parts = panel.mark ? panel.headline.split(panel.mark) : [panel.headline];
    return backdrop(
      <div style={{ width: 1320, background: "#F3EEE2", color: "#111", padding: "50px 70px 60px", transform: `rotate(-1.2deg) scale(${(0.92 + 0.08 * s) * push})`, boxShadow: "0 30px 80px rgba(0,0,0,0.7)", opacity: Math.min(1, s * 1.4) }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", borderBottom: "4px double #111", paddingBottom: 14 }}>
          <div style={{ fontFamily: SERIF, fontWeight: 900, fontSize: 46, letterSpacing: 1 }}>{panel.outlet}</div>
          <div style={{ fontFamily: MONO, fontSize: 24, color: "#444" }}>{panel.date}</div>
        </div>
        <div style={{ marginTop: 34, fontFamily: SERIF, fontWeight: 800, fontSize: panel.headline.length > 60 ? 70 : 86, lineHeight: 1.08, letterSpacing: -1 }}>
          {parts.length > 1 ? (
            <>
              {parts[0]}
              <span style={{ background: `linear-gradient(90deg, #7FEBBB ${hl}%, transparent ${hl}%)`, padding: "0 6px" }}>{panel.mark}</span>
              {parts.slice(1).join(panel.mark)}
            </>
          ) : panel.headline}
        </div>
        {panel.deck && <div style={{ marginTop: 24, fontFamily: SERIF, fontSize: 36, lineHeight: 1.3, color: "#333" }}>{panel.deck}</div>}
      </div>,
    );
  }
  if (panel.type === "memo") {
    const per = Math.max(8, (durationInFrames * 0.55) / Math.max(1, panel.lines.length));
    return backdrop(
      <div style={{ width: 1200, background: "#FFFFFF", color: "#111", padding: "56px 76px", transform: `rotate(0.8deg) scale(${0.92 + 0.08 * s})`, boxShadow: "0 30px 80px rgba(0,0,0,0.7)", opacity: Math.min(1, s * 1.4) }}>
        {panel.from && <div style={{ fontFamily: MONO, fontSize: 24, color: "#666", marginBottom: 10 }}>{panel.from}</div>}
        <div style={{ fontFamily: FONT, fontWeight: 900, fontSize: 64, letterSpacing: -1, borderBottom: "3px solid #111", paddingBottom: 16, marginBottom: 26 }}>{panel.title}</div>
        {panel.lines.map((ln, k) => {
          const o = interpolate(t - k * per, [0, 8], [0, 1], clamp);
          const hl = panel.mark === k ? interpolate(t - k * per, [10, 26], [0, 100], clamp) : 0;
          return (
            <div key={k} style={{ opacity: o, fontFamily: FONT, fontWeight: 700, fontSize: 44, lineHeight: 1.35, marginBottom: 10 }}>
              <span style={{ background: `linear-gradient(90deg, #7FEBBB ${hl}%, transparent ${hl}%)`, padding: "0 6px" }}>{ln}</span>
            </div>
          );
        })}
      </div>,
    );
  }
  if (panel.type === "quote") {
    const toks = panel.text.split(/\s+/);
    const span = Math.max(10, durationInFrames * 0.7 - delay * fps);
    const pp = panel.person ? ep.people?.[panel.person] : undefined;
    return backdrop(
      <div style={{ display: "flex", alignItems: "center", gap: 70, maxWidth: 1600, padding: "0 60px" }}>
        {pp?.image && (
          <div style={{ width: 340, height: 340, borderRadius: "50%", overflow: "hidden", border: `8px solid ${C.money}`, flexShrink: 0, transform: `scale(${0.9 + 0.1 * s})` }}>
            <Duo src={pp.image} style={{ width: "100%", height: "100%" }} imgStyle={{ objectPosition: "50% 22%" }} />
          </div>
        )}
        <div>
          <div style={{ fontFamily: SERIF, fontStyle: "italic", fontWeight: 700, fontSize: panel.text.length > 90 ? 64 : 80, lineHeight: 1.18, color: "#FFF" }}>
            <span style={{ color: C.money }}>“</span>
            {toks.map((w, k) => (
              <span key={k} style={{ opacity: interpolate(t - (k / toks.length) * span, [0, 6], [0.15, 1], clamp) }}>{w} </span>
            ))}
            <span style={{ color: C.money }}>”</span>
          </div>
          <div style={{ marginTop: 30, fontFamily: MONO, fontWeight: 800, fontSize: 34, letterSpacing: 3, color: C.money }}>— {panel.who.toUpperCase()}</div>
        </div>
      </div>,
    );
  }
  // brand: the end card.
  return wrap(
    <>
      <LatMark size={160} />
      <div style={{ marginTop: 30, fontWeight: 900, fontSize: 96, letterSpacing: -2 }}>CAPITAL MAP</div>
      {panel.next && <div style={{ marginTop: 26, fontFamily: MONO, fontWeight: 800, fontSize: 36, letterSpacing: 4, color: C.money }}>NEXT: {panel.next.toUpperCase()}</div>}
    </>,
  );
};
