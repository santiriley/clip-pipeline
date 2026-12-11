import React from "react";
import { AbsoluteFill, Audio, Easing, Sequence, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { Captions } from "./Captions";
import { Music } from "./Music";
import { Globe } from "./Globe";
import { fitCamera, lerpLonLat, ll } from "./geo";
import { displayDate } from "./dates";
import { C, FONT, FPS, MONO } from "./theme";
import { edgeVolume } from "./seam";
import { layout, sceneWords } from "./timing";
import { Beat, City, Episode, Investor, MusicBed, Scene } from "./types";
import { hasMedia } from "./media";
import { IconBadge, Media } from "./scenes/Broll";
import { Portal } from "./Portal";
import { screenOf } from "./camera";
import { StageShot } from "./scenes/Diagram";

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
  /** On-screen series title: "THE LAST 24 HOURS IN VC", "THE LAST 7 DAYS IN VC", or a special's theme. */
  title?: string;
  mode?: "daily" | "week" | "special";
  deals: RoundupDeal[];
  scenes: (Omit<Scene, "kind"> & { kind: "intro" | "deal" | "outro"; deal?: number })[];
  music?: MusicBed;
};

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = Easing.inOut(Easing.cubic);
const CY = 640;

export const Roundup: React.FC<RoundupEp> = (ep) => {
  return <Body ep={ep} />;
};

const Body: React.FC<{ ep: RoundupEp; silent?: boolean }> = ({ ep, silent }) => {
  const frame = useCurrentFrame();
  const { timed } = layout(ep as unknown as Episode);
  const all = fitCamera(ep.deals.map((d) => d.city));
  // US + Europe centroids land near Greenland; keep the wide shot at Atlantic latitudes so both coasts read.
  const wide = { center: [all.center[0], Math.min(all.center[1], 46)] as [number, number], R: Math.min(all.R * 0.95, 900) };
  // With footage up, the pin rides higher so the box (above the deal card) doesn't cover it.
  const target = (i: number) => {
    const s = timed[i].scene as unknown as RoundupEp["scenes"][number];
    if (s.kind === "deal" && s.deal !== undefined) return { center: ll(ep.deals[s.deal].city), R: 1500, cy: footage(s).length ? 400 : CY };
    return { ...wide, cy: CY };
  };

  const idx = Math.max(0, timed.findIndex((t) => frame >= t.from && frame < t.from + t.frames));
  const cur = timed[idx] ?? timed[timed.length - 1];
  const local = (frame - cur.from) / cur.frames;
  const to = target(idx);
  const from = idx > 0 ? target(idx - 1) : to;
  // The camera reaches each company before its page can open (broll.PAGE_LAND, 1.5 s).
  const z = interpolate(frame - cur.from, [0, Math.min(cur.frames * 0.35, 1.4 * FPS)], [0, 1], { ...clamp, easing: ease });
  let center = lerpLonLat(from.center, to.center, z);
  let R = Math.exp(interpolate(z, [0, 1], [Math.log(from.R), Math.log(to.R)]));
  const cy = interpolate(z, [0, 1], [from.cy, to.cy]);

  const scene = cur.scene as unknown as RoundupEp["scenes"][number];
  const focus = scene.kind === "deal" && scene.deal !== undefined ? ep.deals[scene.deal] : undefined;

  // Map, then the company's paper page, then the map again for the next company (Santi, Dec 11). The page opens out
  // of the company's pin while the camera dives into it, and closes back into the pin, as on the single-deal videos.
  const pg = focus ? page(scene) : undefined;
  let portal: { p: number } | null = null;
  if (pg && focus) {
    const a = cur.from + Math.round(pg.from * FPS);
    const b = cur.from + Math.round(pg.to * FPS);
    if (frame >= a && frame < b) {
      const open = interpolate(frame, [a, a + 14], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
      const close = interpolate(frame, [b - 12, b], [1, 0], { ...clamp, easing: Easing.in(Easing.cubic) });
      portal = { p: Math.min(open, close) };
      const dive = Math.pow(portal.p, 1.4);
      center = lerpLonLat(center, ll(focus.city), dive);
      R = R * Math.exp(Math.log(2.4) * dive);
    }
  }
  const pinXY = focus ? screenOf(focus.city, center, R, cy) : [540, cy];
  // Every deal is a pin; the one being read is the green "company" pin, the rest are gold.
  const pins: Investor[] = ep.deals.filter((d) => d !== focus).map((d) => ({ name: d.company, city: d.city, lead: true }));
  const keywords = ep.deals.flatMap((d) => d.company.split(/\s+/)).filter((k) => k.length > 2);

  return (
    <AbsoluteFill style={{ background: "transparent" }}>
      <Music music={ep.music} />
      <Globe
        center={center}
        R={R}
        cy={cy}
        company={focus ? { name: focus.company, what: focus.what, city: focus.city } : undefined}
        investors={pins}
        arcs={pins.map(() => 0)}
        // The cover is the title alone over the globe: pin labels fade in once the first deal starts.
        labels={scene.kind === "intro" ? 0 : idx === 1 ? interpolate(frame - cur.from, [0, 10], [0, 1], clamp) : 1}
        layoutCam={{ center: to.center, R: to.R, cy: to.cy }}
        pulse={frame}
        dim={scene.kind === "outro" ? 0.55 : 0}
      />
      {timed.map(({ scene: sc, from: f0, frames, index }) => {
        const s = sc as unknown as RoundupEp["scenes"][number];
        return (
          <Sequence key={index} from={f0} durationInFrames={frames} layout="none">
            {s.kind === "intro" && <Title title={ep.title || "THE LAST 24 HOURS IN VC"} />}
            {s.kind === "intro" && <Intro ep={ep} />}
            {s.kind === "deal" && s.deal !== undefined && <DealCard ep={ep} n={s.deal} />}
            {s.kind === "deal" && footage(s).map((b, i, all) => (
              <Sequence key={`b${i}`} from={Math.round(b.from * FPS)} durationInFrames={Math.max(1, Math.round((b.to - b.from) * FPS))} layout="none">
                <Footage beat={b} index={i} prev={all[i - 1]} last={i === all.length - 1} />
              </Sequence>
            ))}
            {s.kind === "deal" && s.deal !== undefined && index === idx && portal && (
              <Portal p={portal.p} x={pinXY[0]} y={pinXY[1]} paper>
                <Page ep={ep} n={s.deal} beat={page(s)!} words={sceneWords(sc)} />
              </Portal>
            )}
            {s.kind === "outro" && <Outro ep={ep} />}
            {s.audio && !silent && <Audio src={staticFile(s.audio)} trimBefore={Math.round((s.audioOffsetSec ?? 0) * FPS)} volume={(f) => edgeVolume(f, frames, index > 0)} />}
            {/* Below the deal card (it ends near 1640) and the outro's board, not over their last lines. */}
            {!silent && <Captions words={sceneWords(sc)} keywords={keywords} paper={index === idx && !!portal && portal.p >= 0.95} top={index === idx && portal ? 1530 : s.kind === "intro" ? 1500 : 1690} />}
          </Sequence>
        );
      })}
    </AbsoluteFill>
  );
};

type RScene = RoundupEp["scenes"][number];
/** The deal's paper page (broll.page_beat), if it has one. */
const page = (s: RScene): Beat | undefined => (s.shots ?? []).find((b) => b.kind === "diagram" && b.diagram?.items?.length);
/** Footage plays only for a deal with no page. */
const footage = (s: RScene): Beat[] => (page(s) ? [] : (s.shots ?? []).filter((b) => b.kind === "image"));

const INK = "#121212";
const FADED = "#6E6A62";

/** What the company does, drawn in ink on paper. No money, no investors, no city: those stay on the map. */
const Page: React.FC<{ ep: RoundupEp; n: number; beat: Beat; words: { text: string; start: number; end: number }[] }> = ({ ep, n, beat, words }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const d = ep.deals[n];
  const a = Math.round(beat.from * fps);
  const s = spring({ frame: f - a, fps, config: { damping: 16, stiffness: 150 } });
  const name = d.company.length > 14 ? 96 : 128;
  return (
    <div style={{ position: "absolute", inset: 0 }}>
      <div style={{ position: "absolute", left: 70, right: 70, top: 230, color: INK, opacity: s, transform: `translateY(${(1 - s) * 50}px)` }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontFamily: MONO, fontWeight: 800, fontSize: 24, letterSpacing: 3, color: FADED }}>
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <div style={{ width: 12, height: 12, borderRadius: 6, background: C.money }} />
            WHAT IT DOES
          </div>
          <div>{n + 1} / {ep.deals.length}</div>
        </div>
        <div style={{ marginTop: 12, height: 4, background: INK }} />
        <div style={{ marginTop: 26, fontFamily: FONT, fontWeight: 900, fontSize: name, lineHeight: 1, letterSpacing: -2 }}>{d.company}</div>
        <div style={{ marginTop: 14, fontFamily: FONT, fontWeight: 700, fontSize: 46, lineHeight: 1.18, color: FADED, display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" }}>{d.what}</div>
        <div style={{ marginTop: 24, height: 3, background: INK }} />
      </div>
      <Sequence from={a} durationInFrames={Math.max(1, Math.round((beat.to - beat.from) * fps))} layout="none">
        <StageShot beat={beat} words={words} />
      </Sequence>
    </div>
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
  const series = /^THE LAST (\d+) (\w+) IN (VENTURE|VC)$/.exec(title);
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
  // The series cover, motionmedialabs-style: "THE LAST / 24 HOURS / IN VC" big over the globe, the number in green.
  const word = series[2];
  const big = Math.min(210, 940 / ((series[1].length + 1 + word.length) * 0.6));
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: 380, textAlign: "center", fontFamily: FONT, fontWeight: 900, color: "#FFFFFF", opacity: Math.min(1, s * 1.4) * out, transform: `scale(${0.9 + 0.1 * s})`, textShadow: "0 6px 28px rgba(0,0,0,0.9)" }}>
      <div style={{ fontSize: 72, letterSpacing: 2, lineHeight: 1 }}>THE LAST</div>
      <div style={{ fontSize: big, letterSpacing: -6, lineHeight: 0.95, marginTop: 6 }}>
        <span style={{ color: C.money }}>{series[1]}</span> {word}
      </div>
      <div style={{ margin: "10px auto 0", width: 620, height: 8, borderRadius: 4, background: C.money }} />
      <div style={{ fontSize: 96, letterSpacing: 2, lineHeight: 1, marginTop: 16 }}>IN VC</div>
    </div>
  );
};

/** The deal's footage, in a labeled box sitting right above its card (same family as the singles' footage box). */
const Footage: React.FC<{ beat: Beat; index: number; prev?: Beat; last: boolean }> = ({ beat, index, prev, last }) => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  if (!hasMedia(beat)) return null;
  const first = !prev;
  const enter = first ? spring({ frame: f - 3, fps, config: { damping: 15, stiffness: 170 } }) : 1;
  const leave = last ? interpolate(f, [durationInFrames - 6, durationInFrames], [1, 0], clamp) : 1;
  const sc = Math.min(enter, leave);
  const wipe = first ? 1 : interpolate(f, [0, 7], [0, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
  const t = f / Math.max(1, durationInFrames);
  const label = (beat.label || "").toUpperCase();
  const credit = (beat.credit || "").replace(/^(Photo|Image|Video): /, "");
  return (
    <div style={{ position: "absolute", left: 60, right: 60, top: 625, opacity: Math.min(1, sc * 1.3), transform: `translateY(${(1 - sc) * 70}px) scale(${0.92 + 0.08 * sc})` }}>
      <IconBadge svg={beat.icon} prev={first ? undefined : prev?.icon} />
      <div style={{ borderRadius: 14, overflow: "hidden", background: "#0A0A0A", boxShadow: "0 24px 60px rgba(0,0,0,0.6)" }}>
        <div style={{ padding: beat.icon ? "10px 18px 10px 96px" : "10px 18px", display: "flex", alignItems: "center", justifyContent: "space-between", fontFamily: MONO, fontWeight: 800 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10, fontSize: 22, color: "#FFFFFF", letterSpacing: 1 }}>
            <div style={{ width: 10, height: 10, borderRadius: 5, background: beat.video ? "#FF3B30" : C.key }} />
            {label.length > 36 ? label.slice(0, 35) + "…" : label}
          </div>
          <div style={{ fontSize: 15, color: "#9A9A9A", letterSpacing: 0.5, maxWidth: 380, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{credit.toUpperCase()}</div>
        </div>
        <div style={{ position: "relative", height: 430, margin: "0 8px 8px", borderRadius: 8, overflow: "hidden", background: "#000" }}>
          {!first && prev?.image && <Media beat={{ ...prev, video: undefined }} index={index - 1} t={1} />}
          <div style={{ position: "absolute", inset: 0, clipPath: `inset(0 ${(1 - wipe) * 100}% 0 0)` }}>
            <Media beat={beat} index={index} t={t} />
          </div>
        </div>
      </div>
    </div>
  );
};

const Intro: React.FC<{ ep: RoundupEp }> = ({ ep }) => {
  const s = usePop(4);
  return (
    <div style={{ position: "absolute", left: 70, right: 70, top: 1130, fontFamily: FONT, color: C.text, opacity: s, transform: `translateY(${(1 - s) * 50}px)` }}>
      <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 32, letterSpacing: 5, color: C.money }}>{ep.mode === "week" ? "THIS WEEK" : ep.mode === "special" ? "THE ROUNDS BEHIND IT" : "TODAY"}</div>
      <div style={{ marginTop: 18, fontWeight: 900, fontSize: 96, lineHeight: 1, letterSpacing: -2 }}>{ep.deals.length} rounds. {total(ep)}.</div>
      <div style={{ marginTop: 22, fontFamily: MONO, fontSize: 30, color: C.muted, letterSpacing: 2 }}>{displayDate(ep.date)} · US + EUROPE</div>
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
