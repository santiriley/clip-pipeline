import React from "react";
import { AbsoluteFill, Audio, Easing, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Globe } from "./Globe";
import { lerpLonLat } from "./geo";
import { C, FONT, FPS, MONO } from "./theme";
import { layout } from "./timing";
import { City, Episode, Investor, Scene } from "./types";

/**
 * Long-form (16:9, 8-15 min): one story told over the same satellite globe as the Shorts. The globe sits centre
 * frame, and slides left when a panel (a card, a counting number, a bar chart, a list) needs the right half.
 * A chapter opens with a full-frame title card, and a thin timeline along the bottom tracks the year.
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
  | { type: "brand"; next?: string; center?: boolean };

export type LongScene = Omit<Scene, "kind"> & {
  kind?: "scene";
  /** Opens a chapter with a full-frame title card. */
  chapter?: { n: number; title: string; year: string };
  /** The year the story is in, for the bottom timeline. Carried forward. */
  year?: number;
  /** Named camera from ep.cams. Carried forward. */
  cam?: string;
  /** Pin ids on the globe. Carried forward; new ones draw their arc in. */
  pins?: string[];
  /** Pin ids whose arcs break and fade during this scene (they are gone from the next one). */
  cut?: string[];
  /** 0..1 darken over the globe. Not carried forward. */
  dim?: number;
  /** false hides the pin tags for this scene (a crowded wide shot). */
  labels?: boolean;
  panel?: Panel;
};

export type LongEp = {
  id: string;
  format: "longform";
  title: string;
  /** The firm, drawn as the green home pin. */
  home: { name: string; city: City };
  pins: Record<string, { name: string; city: City }>;
  cams: Record<string, Cam>;
  /** Timeline range for the bottom bar, e.g. [1972, 2026]. */
  years?: [number, number];
  scenes: LongScene[];
};

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = Easing.inOut(Easing.cubic);
const GCY = 960; // the globe's centre inside its 1080x1920 drawing space
const CHAPTER_SEC = 3.2;

/** Resolve carried-forward state for every scene. */
const resolve = (ep: LongEp) => {
  let cam = Object.keys(ep.cams)[0];
  let pins: string[] = [];
  let year = ep.years?.[0] ?? 0;
  return ep.scenes.map((s) => {
    const prevPins = pins;
    if (s.cam) cam = s.cam;
    if (s.pins) pins = s.pins;
    if (s.year) year = s.year;
    return { cam, pins, prevPins, year, panel: !!s.panel && !s.panel.center };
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
  const z = interpolate(sec, [camStart, camStart + 2.2], [0, 1], { ...clamp, easing: ease });
  const a = ep.cams[p.cam];
  const b = ep.cams[s.cam];
  const center = lerpLonLat(a.center, b.center, z);
  const R = Math.exp(interpolate(z, [0, 1], [Math.log(a.R), Math.log(b.R)]));

  // Globe slides left when a side panel is up.
  const slide = interpolate(sec, [0, 0.8], [p.panel ? 1 : 0, s.panel ? 1 : 0], { ...clamp, easing: ease });
  const gcx = interpolate(slide, [0, 1], [LW / 2, 560]);
  const tagMax = interpolate(slide, [0, 1], [LW, 1090]);

  // Pins: the scene's set. New ones draw their arc in, staggered; cut ones shrink away.
  const ids = s.pins;
  const fresh = ids.filter((id) => !p.pins.includes(id) || i === 0);
  const investors: Investor[] = ids.map((id) => ({ name: ep.pins[id].name, city: ep.pins[id].city, lead: false }));
  const arcs = ids.map((id) => {
    if (sc.cut?.includes(id)) return interpolate(sec, [1.2, 3], [1, 0], { ...clamp, easing: ease });
    const k = fresh.indexOf(id);
    if (k < 0) return 1;
    const t0 = camStart + 1.4 + k * 0.35;
    return interpolate(sec, [t0, t0 + 1.1], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  });
  // Tags hide under a centred panel or where a scene asks (crowded wide shots).
  const showTags = (sc: LongScene | undefined) => !!sc && sc.labels !== false && !sc.panel?.center;
  const labels = interpolate(sec, [0, 0.6], [i > 0 && showTags(ep.scenes[i - 1]) ? 1 : 0, showTags(sc) ? 1 : 0], clamp);
  const prevDim = i > 0 ? ep.scenes[i - 1].dim ?? 0 : 1;
  const dim = interpolate(sec, [0, 1], [prevDim, sc.dim ?? 0], clamp);

  return (
    <AbsoluteFill style={{ background: "radial-gradient(90% 90% at 50% 50%, #0A1424 0%, #03060B 75%)", overflow: "hidden" }}>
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
          vector={interpolate(R, [3000, 9000], [0, 1], clamp)}
          company={{ ...ep.home, what: "" }}
          investors={investors}
          arcs={arcs}
          labels={labels}
          layoutCam={{ center: b.center, R: b.R, cy: GCY }}
          pulse={frame}
          outward
        />
      </div>
      {dim > 0 && <AbsoluteFill style={{ background: C.bg0, opacity: dim * 0.92 }} />}
      <Timeline ep={ep} year={interpolate(sec, [0, 1.2], [p.year, s.year], { ...clamp, easing: ease })} />
      <Brand />
      {timed.map(({ from, frames, index }) => {
        const scene = ep.scenes[index];
        const last = index === timed.length - 1;
        return (
          <Sequence key={index} from={from} durationInFrames={last ? total - from : frames} layout="none">
            {scene.panel && <PanelView panel={scene.panel} delay={scene.chapter ? CHAPTER_SEC : 0.5} />}
            {scene.chapter && <ChapterCard {...scene.chapter} />}
            {scene.audio && <Audio src={staticFile(scene.audio)} trimBefore={Math.round((scene.audioOffsetSec ?? 0) * FPS)} />}
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};

/** The Latitude mark: a flat disc in five bands, the middle one green and running out past the right edge. */
const LatMark: React.FC<{ size: number }> = ({ size }) => {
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
  <div style={{ position: "absolute", left: 48, top: 40, fontFamily: MONO, fontWeight: 800, fontSize: 22, letterSpacing: 5, color: C.text, opacity: 0.7, display: "flex", alignItems: "center", gap: 14 }}>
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
    <svg width={LW} height={80} style={{ position: "absolute", left: 0, bottom: 0 }}>
      <line x1={x0} x2={x1} y1={44} y2={44} stroke={C.muted} strokeOpacity={0.35} strokeWidth={2} />
      <line x1={x0} x2={x} y1={44} y2={44} stroke={C.money} strokeWidth={3} />
      {ticks.map((t) => {
        const tx = x0 + ((t - y0) / (y1 - y0)) * (x1 - x0);
        return (
          <g key={t}>
            <line x1={tx} x2={tx} y1={38} y2={50} stroke={C.muted} strokeOpacity={0.5} strokeWidth={2} />
            <text x={tx} y={72} textAnchor="middle" fontFamily={MONO} fontSize={16} fill={C.muted} opacity={0.7}>{t}</text>
          </g>
        );
      })}
      <circle cx={x} cy={44} r={8} fill={C.money} />
      <text x={x} y={26} textAnchor="middle" fontFamily={MONO} fontWeight={800} fontSize={20} fill={C.text}>{Math.round(year)}</text>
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
      <div style={{ textAlign: "center", transform: `translateY(${(1 - s) * 30}px)` }}>
        <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 30, letterSpacing: 8, color: C.money }}>
          {n > 0 ? `CHAPTER ${n}` : "PROLOGUE"} · {year}
        </div>
        <div style={{ margin: "22px auto 0", width: 520 * bar, height: 4, background: C.money }} />
        <div style={{ margin: "30px auto 0", maxWidth: 1500, fontWeight: 900, fontSize: title.length > 22 ? 104 : 128, letterSpacing: -3, lineHeight: 1 }}>{title.toUpperCase()}</div>
      </div>
    </AbsoluteFill>
  );
};

const fmt = (v: number, d = 0) => v.toLocaleString("en-US", { minimumFractionDigits: d, maximumFractionDigits: d });

const PanelView: React.FC<{ panel: Panel; delay: number }> = ({ panel, delay }) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const t = f - delay * fps;
  const s = spring({ frame: t, fps, config: { damping: 16, stiffness: 120 } });
  const out = interpolate(f, [durationInFrames - 10, durationInFrames], [1, 0], clamp);
  const box: React.CSSProperties = panel.center
    ? { position: "absolute", left: 260, right: 260, top: 0, bottom: 90, display: "flex", flexDirection: "column", justifyContent: "center", alignItems: "center", textAlign: "center" }
    : { position: "absolute", left: 1110, right: 90, top: 0, bottom: 90, display: "flex", flexDirection: "column", justifyContent: "center" };
  const wrap = (children: React.ReactNode) => (
    <div style={{ ...box, fontFamily: FONT, color: C.text, opacity: Math.max(0, Math.min(1, s * 1.3)) * out, transform: `translateY(${(1 - s) * 40}px)` }}>{children}</div>
  );
  const kicker = (k?: string) =>
    k ? <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 26, letterSpacing: 5, color: C.money, marginBottom: 18 }}>{k}</div> : null;

  if (panel.type === "card") {
    return wrap(
      <>
        {kicker(panel.kicker)}
        <div style={{ fontWeight: 900, fontSize: panel.big.length > 26 ? 64 : 88, lineHeight: 1.02, letterSpacing: -2 }}>{panel.big}</div>
        {panel.small && <div style={{ marginTop: 22, fontWeight: 600, fontSize: 34, lineHeight: 1.3, color: C.muted }}>{panel.small}</div>}
      </>,
    );
  }
  if (panel.type === "counter") {
    const v = interpolate(t, [6, 6 + 2.2 * fps], [panel.from, panel.to], { ...clamp, easing: Easing.out(Easing.cubic) });
    return wrap(
      <>
        {kicker(panel.kicker)}
        <div style={{ fontWeight: 900, fontSize: panel.center ? 200 : 150, lineHeight: 1, letterSpacing: -6, color: C.money, fontVariantNumeric: "tabular-nums" }}>
          {panel.prefix ?? ""}
          {fmt(v, panel.decimals ?? 0)}
          {panel.suffix ?? ""}
        </div>
        {panel.label && <div style={{ marginTop: 20, fontWeight: 700, fontSize: 36, color: C.muted }}>{panel.label}</div>}
      </>,
    );
  }
  if (panel.type === "bars") {
    const max = Math.max(...panel.bars.map((b) => b.value));
    return wrap(
      <>
        <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 26, letterSpacing: 5, color: C.money, marginBottom: 28 }}>{panel.title}</div>
        {panel.bars.map((b, k) => {
          const g = interpolate(t, [8 + k * 6, 8 + k * 6 + 30], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
          // Square-root scale so a $3M bar is still visible next to a $13.6B one; the labels carry the real numbers.
          const w = Math.max(0.015, Math.sqrt(b.value / max));
          return (
            <div key={k} style={{ marginBottom: 22 }}>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 30, fontWeight: 800 }}>
                <span>{b.label}</span>
                <span style={{ color: b.dim ? C.muted : C.money, opacity: g }}>{b.display}</span>
              </div>
              <div style={{ marginTop: 8, height: 22, background: "rgba(143,166,194,0.14)", borderRadius: 4 }}>
                <div style={{ width: `${w * g * 100}%`, height: "100%", background: b.dim ? C.muted : C.money, borderRadius: 4 }} />
              </div>
            </div>
          );
        })}
        {panel.note && <div style={{ marginTop: 10, fontFamily: MONO, fontSize: 20, color: C.muted }}>{panel.note}</div>}
      </>,
    );
  }
  if (panel.type === "list") {
    // Items arrive one by one across the first ~70% of the scene, roughly as they are read out.
    const span = Math.max(1, durationInFrames * 0.7 - delay * fps);
    return wrap(
      <>
        {kicker(panel.kicker)}
        <div style={{ display: "flex", flexWrap: "wrap", gap: "14px 18px", justifyContent: panel.center ? "center" : "flex-start", maxWidth: panel.center ? 1300 : undefined }}>
          {panel.items.map((it, k) => {
            const at = (k / panel.items.length) * span;
            const o = interpolate(t, [at, at + 8], [0, 1], clamp);
            return (
              <span key={k} style={{ opacity: o, transform: `scale(${0.9 + 0.1 * o})`, background: "#F4F4F0", color: "#0A0A0A", fontFamily: MONO, fontWeight: 800, fontSize: 40, padding: "10px 22px", letterSpacing: 1 }}>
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
        <div style={{ display: "flex", flexDirection: "column", gap: 26 }}>
          {panel.items.map((it, k) => {
            const o = interpolate(t, [k * 12, k * 12 + 12], [0, 1], clamp);
            return (
              <div key={k} style={{ opacity: o, borderLeft: `8px solid ${C.money}`, paddingLeft: 26 }}>
                <div style={{ fontWeight: 900, fontSize: 64, letterSpacing: -1.5 }}>{it.name}</div>
                <div style={{ marginTop: 4, fontWeight: 600, fontSize: 32, color: C.muted }}>{it.role}</div>
              </div>
            );
          })}
        </div>
      </>,
    );
  }
  // brand: the end card.
  return wrap(
    <>
      <LatMark size={150} />
      <div style={{ marginTop: 30, fontWeight: 900, fontSize: 80, letterSpacing: -2 }}>CAPITAL MAP</div>
      {panel.next && <div style={{ marginTop: 26, fontFamily: MONO, fontWeight: 800, fontSize: 30, letterSpacing: 4, color: C.money }}>NEXT: {panel.next.toUpperCase()}</div>}
    </>,
  );
};
