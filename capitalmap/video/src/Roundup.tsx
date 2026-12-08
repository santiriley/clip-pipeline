import React from "react";
import { AbsoluteFill, Audio, Easing, Freeze, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Captions } from "./Captions";
import { Globe } from "./Globe";
import { fitCamera, lerpLonLat, ll } from "./geo";
import { C, FONT, FPS, MONO } from "./theme";
import { layout, sceneWords } from "./timing";
import { City, Episode, Investor, Scene } from "./types";

export type RoundupDeal = {
  company: string;
  what: string;
  amount: string;
  amountValue: number;
  round: string;
  lead: string;
  source: string;
  url?: string;
  city: City;
};

export type RoundupEp = {
  id: string;
  format: "roundup";
  date: string;
  kicker: string;
  /** On-screen series title: "THE LAST 24 HOURS IN VENTURE", "THE LAST 7 DAYS IN VENTURE", or a special's theme. */
  title?: string;
  mode?: "daily" | "week" | "special";
  deals: RoundupDeal[];
  scenes: (Omit<Scene, "kind"> & { kind: "intro" | "deal" | "outro"; deal?: number })[];
};

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = Easing.inOut(Easing.cubic);
const CY = 640;

// Grid cover: the intro title once it's in, frozen and silent for the first 2 frames (see CapitalMap.tsx).
export const Roundup: React.FC<RoundupEp> = (ep) => {
  const frame = useCurrentFrame();
  if (frame < 2) {
    return (
      <Freeze frame={Math.round(1.6 * FPS)}>
        <Body ep={ep} silent />
      </Freeze>
    );
  }
  return <Body ep={ep} />;
};

const Body: React.FC<{ ep: RoundupEp; silent?: boolean }> = ({ ep, silent }) => {
  const frame = useCurrentFrame();
  const { timed } = layout(ep as unknown as Episode);
  const all = fitCamera(ep.deals.map((d) => d.city));
  // US + Europe centroids land near Greenland; keep the wide shot at Atlantic latitudes so both coasts read.
  const wide = { center: [all.center[0], Math.min(all.center[1], 46)] as [number, number], R: Math.min(all.R * 0.95, 900) };
  const target = (i: number) => {
    const s = timed[i].scene as unknown as RoundupEp["scenes"][number];
    if (s.kind === "deal" && s.deal !== undefined) return { center: ll(ep.deals[s.deal].city), R: 1500 };
    return wide;
  };

  const idx = Math.max(0, timed.findIndex((t) => frame >= t.from && frame < t.from + t.frames));
  const cur = timed[idx] ?? timed[timed.length - 1];
  const local = (frame - cur.from) / cur.frames;
  const to = target(idx);
  const from = idx > 0 ? target(idx - 1) : to;
  const z = interpolate(local, [0, 0.35], [0, 1], { ...clamp, easing: ease });
  const center = lerpLonLat(from.center, to.center, z);
  const R = Math.exp(interpolate(z, [0, 1], [Math.log(from.R), Math.log(to.R)]));

  const scene = cur.scene as unknown as RoundupEp["scenes"][number];
  const focus = scene.kind === "deal" && scene.deal !== undefined ? ep.deals[scene.deal] : undefined;
  // Every deal is a pin; the one being read is the green "company" pin, the rest are gold.
  const pins: Investor[] = ep.deals.filter((d) => d !== focus).map((d) => ({ name: d.company, city: d.city, lead: true }));
  const keywords = ep.deals.flatMap((d) => d.company.split(/\s+/)).filter((k) => k.length > 2);

  return (
    <AbsoluteFill style={{ background: "radial-gradient(120% 80% at 50% 35%, #0A1424 0%, #03060B 70%)" }}>
      <Globe
        center={center}
        R={R}
        cy={CY}
        company={focus ? { name: focus.company, what: focus.what, city: focus.city } : undefined}
        investors={pins}
        arcs={pins.map(() => 0)}
        labels={1}
        layoutCam={{ center: to.center, R: to.R, cy: CY }}
        pulse={frame}
        dim={scene.kind === "outro" ? 0.55 : 0}
      />
      {timed.map(({ scene: sc, from: f0, frames, index }) => {
        const s = sc as unknown as RoundupEp["scenes"][number];
        return (
          <Sequence key={index} from={f0} durationInFrames={frames} layout="none">
            {s.kind === "intro" && <Title title={ep.title || "THE LAST 24 HOURS IN VENTURE"} />}
            {s.kind === "intro" && <Intro ep={ep} />}
            {s.kind === "deal" && s.deal !== undefined && <DealCard ep={ep} n={s.deal} />}
            {s.kind === "outro" && <Outro ep={ep} />}
            {s.audio && !silent && <Audio src={staticFile(s.audio)} trimBefore={Math.round((s.audioOffsetSec ?? 0) * FPS)} />}
            {!silent && <Captions words={sceneWords(sc)} keywords={keywords} />}
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};

/** "Undisclosed" or a bare "Funding round" says nothing on screen: leave it out. */
const roundLabel = (r: string) => (/^(undisclosed|funding|funding round|round|venture round)?$/i.test(r.trim()) ? "" : r);

const usePop = (delay = 0) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  return spring({ frame: f - delay, fps, config: { damping: 14, stiffness: 140 } });
};

const total = (ep: RoundupEp) => {
  const usd = ep.deals.reduce((a, d) => a + (d.amountValue || 0), 0);
  return usd >= 1000 ? `$${(usd / 1000).toFixed(1)}B` : `$${Math.round(usd)}M`;
};

/** The series cover, identical every day so the grid and the feed read as one daily ritual: a big red 24. */
const Title: React.FC<{ title: string }> = ({ title }) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const s = spring({ frame: f, fps, config: { damping: 16, stiffness: 220 } });
  const out = interpolate(f, [durationInFrames - 8, durationInFrames], [1, 0], clamp);
  const shadow = "0 4px 18px rgba(0,0,0,0.85)";
  const series = /^THE LAST (\d+) (\w+) IN VENTURE$/.exec(title);
  if (!series) {
    // A special: its theme, big, with a small series label above it.
    // One line at up to 96px if it fits the width (~0.62em per capital), else two lines at 72px: either way the
    // title ends above the captions line (top 250).
    const size = title.length * 0.62 * 96 <= 960 ? 96 : 72;
    return (
      <div style={{ position: "absolute", left: 50, right: 50, top: 24, textAlign: "center", fontFamily: FONT, fontWeight: 900, color: "#FFFFFF", opacity: Math.min(1, s * 1.4) * out, transform: `scale(${0.92 + 0.08 * s})`, textShadow: shadow }}>
        <div style={{ fontFamily: MONO, fontSize: 30, letterSpacing: 6, color: C.money }}>CAPITAL MAP SPECIAL</div>
        <div style={{ marginTop: 6, fontSize: size, lineHeight: 0.98, letterSpacing: -2 }}>{title}</div>
      </div>
    );
  }
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: 24, textAlign: "center", fontFamily: FONT, fontWeight: 900, color: "#FFFFFF", opacity: Math.min(1, s * 1.4) * out, transform: `scale(${0.92 + 0.08 * s})`, textShadow: shadow }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 22, lineHeight: 1 }}>
        <span style={{ fontSize: 58, letterSpacing: -1 }}>THE LAST</span>
        <span style={{ fontSize: 116, color: C.money, letterSpacing: -5 }}>{series[1]}</span>
        <span style={{ fontSize: 58, letterSpacing: -1 }}>{series[2]}</span>
      </div>
      <div style={{ marginTop: 0, fontSize: 58, letterSpacing: -1, lineHeight: 1 }}>IN VENTURE</div>
    </div>
  );
};

const Intro: React.FC<{ ep: RoundupEp }> = ({ ep }) => {
  const s = usePop(4);
  return (
    <div style={{ position: "absolute", left: 70, right: 70, top: 1130, fontFamily: FONT, color: C.text, opacity: s, transform: `translateY(${(1 - s) * 50}px)` }}>
      <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 32, letterSpacing: 5, color: C.money }}>{ep.mode === "week" ? "THIS WEEK" : ep.mode === "special" ? "THE ROUNDS BEHIND IT" : "TODAY"}</div>
      <div style={{ marginTop: 18, fontWeight: 900, fontSize: 96, lineHeight: 1, letterSpacing: -2 }}>{ep.deals.length} rounds. {total(ep)}.</div>
      <div style={{ marginTop: 22, fontFamily: MONO, fontSize: 30, color: C.muted, letterSpacing: 2 }}>{ep.date.toUpperCase()} · US + EUROPE</div>
    </div>
  );
};

const DealCard: React.FC<{ ep: RoundupEp; n: number }> = ({ ep, n }) => {
  const d = ep.deals[n];
  const s = usePop(6);
  const outlet = d.source.replace(/ \(.*\)$/, "");
  return (
    <div style={{ position: "absolute", left: 60, right: 60, top: 1120, fontFamily: FONT, color: C.text, opacity: s, transform: `translateY(${(1 - s) * 60}px)` }}>
      <div style={{ background: "rgba(5,10,18,0.88)", borderRadius: 18, border: "1px solid rgba(143,166,194,0.25)", padding: "30px 36px" }}>
        <div style={{ display: "flex", justifyContent: "space-between", fontFamily: MONO, fontSize: 28, color: C.muted, letterSpacing: 3 }}>
          <span>{d.city.name.toUpperCase()}</span>
          <span>{n + 1} / {ep.deals.length}</span>
        </div>
        <div style={{ marginTop: 10, fontWeight: 900, fontSize: d.company.length > 16 ? 64 : 80, lineHeight: 1.02 }}>{d.company}</div>
        <div style={{ marginTop: 8, fontWeight: 700, fontSize: 34, color: C.muted }}>{d.what}</div>
        <div style={{ marginTop: 18, display: "flex", alignItems: "baseline", gap: 22 }}>
          <span style={{ fontWeight: 900, fontSize: 96, color: C.money, letterSpacing: -3 }}>{d.amount}</span>
          <span style={{ fontWeight: 800, fontSize: 44 }}>{roundLabel(d.round)}</span>
        </div>
        {d.lead && <div style={{ marginTop: 10, borderLeft: `6px solid ${C.lead}`, paddingLeft: 20, fontWeight: 800, fontSize: 38 }}>Led by {d.lead}</div>}
        <div style={{ marginTop: 18, fontFamily: MONO, fontSize: 24, color: C.muted }}>SOURCE: {outlet.toUpperCase()}</div>
      </div>
    </div>
  );
};

const Outro: React.FC<{ ep: RoundupEp }> = ({ ep }) => {
  const s = usePop(4);
  return (
    <div style={{ position: "absolute", left: 70, right: 70, top: ep.deals.length > 7 ? 1010 : 1080, fontFamily: FONT, color: C.text, opacity: s }}>
      <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 30, letterSpacing: 5, color: C.money }}>TODAY'S BOARD</div>
      <div style={{ marginTop: 16, display: "flex", flexDirection: "column", gap: ep.deals.length > 7 ? 6 : 12 }}>
        {ep.deals.map((d) => (
          <div key={d.company} style={{ display: "flex", justifyContent: "space-between", fontSize: ep.deals.length > 7 ? 34 : 40, fontWeight: 800, borderBottom: "1px solid rgba(143,166,194,0.2)", paddingBottom: ep.deals.length > 7 ? 5 : 8 }}>
            <span>{d.company}</span>
            <span style={{ color: C.money }}>{d.amount} <span style={{ color: C.muted, fontWeight: 600, fontSize: 30 }}>{roundLabel(d.round)}</span></span>
          </div>
        ))}
      </div>
      <div style={{ marginTop: 30, fontFamily: MONO, fontWeight: 800, fontSize: 26, letterSpacing: 5, color: C.money }}>CAPITAL MAP · DAILY</div>
    </div>
  );
};
