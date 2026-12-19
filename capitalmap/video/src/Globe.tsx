import React, { useMemo } from "react";
import { geoArea, geoDistance, geoInterpolate, geoOrthographic, geoPath } from "d3-geo";
import { staticFile } from "remotion";
import { Earth } from "./Earth";
import { Flag, hasFlag } from "./Flags";
import { BORDERS, LAND, US_STATES, countryOf, ll } from "./geo";
import ISO2 from "./iso2.json";
import { C, FPS, MONO, W } from "./theme";
import { City, Investor, Landing, VisualBeat } from "./types";
import { useLook } from "./look";

type Props = {
  center: [number, number];
  R: number;
  cy?: number;
  company?: { name: string; what: string; city: City; logo?: string };
  investors?: Investor[];
  /** 0..1 per investor: how much of each arc is drawn. */
  arcs?: number[];
  /** 0..1: how visible the pins, flags and tags are. */
  labels?: number;
  /** 0..1, multiplies labels for investor tags only (the hook shows the company's tag alone). */
  investorLabels?: number;
  /** Camera used to solve tag placement once (the most crowded view). Defaults to the current camera. */
  layoutCam?: { center: [number, number]; R: number; cy: number };
  /** 0..1: the company callout card. */
  callout?: number;
  pulse?: number; // frame counter for the company pulse
  dim?: number; // 0..1 darken overlay
  /** Draw arcs from the company out to each pin (long-form: a firm's money going out) instead of pins inward. */
  outward?: boolean;
  /** Origin route: arc each stop to the next, and the last stop to the company, instead of every pin to the company. */
  chain?: boolean;
  /** Drawing width (default the 1080 Shorts frame) and the globe's centre x inside it (default the middle). */
  width?: number;
  cx?: number;
  /** Tags stay left of this x (default: the drawing width), so a side panel never covers them. */
  tagMax?: number;
  /** Country flags over the pins (off for street-level views where every pin is the same country). */
  flags?: boolean;
  /** Pins closer than this (radians) share one tag. */
  groupRad?: number;
  /** 0..1: cover the satellite image with a flat vector map (street-level zoom, where the texture is a blur). */
  vector?: number;
  /** Fill strength of the countries in the story (0.16 default; lower on street maps where one country fills the frame). */
  tint?: number;
  /** A label that scales in on its city for about two seconds, one every few seconds. */
  landings?: Landing[];
  /** Timed annotations from the script: a new one every 2 to 4 seconds. */
  beats?: VisualBeat[];
  /** Satellite grade. Shorts run it dark and muted so the cards and the raised countries carry the colour. */
  grade?: { sat: number; gain: number };
  /** Colour of the dim wash (default the brand navy). */
  dimColor?: string;
  /** Story countries drawn raised: filled with their flag, a white outline and a drop shadow under them. */
  raised?: boolean;
};

const H = 1920;

const FS1 = 26;
const FS2 = 21;
/** A shared tag lists two names at most ("DST GLOBAL PARTNERS + QUANTUMLIGHT +1"), so it never runs off the frame. */
export const shortName = (name: string): string => {
  const parts = name.split(/\s+[+•·]\s+/).filter(Boolean);
  if (parts.length < 2 || (parts.length === 2 && name.length <= 40)) return name;
  const two = parts.slice(0, 2).join(" + ");
  if (parts.length === 2 || two.length > 40) return `${parts[0]} +${parts.length - 1}`;
  return `${two} +${parts.length - 2}`;
};

const tagSize = (name: string, place: string) => {
  const w1 = name.length * FS1 * 0.62 + 28;
  const w2 = place.length * FS2 * 0.62 + 22;
  return { w1, w2, w: Math.max(w1, w2), h: FS1 + 16 + FS2 + 12 };
};

/** Black name tag over a white place tag, monospace caps, left edges aligned at x. */
const Tag: React.FC<{ x: number; y: number; name: string; place: string; accent: string }> = ({ x, y, name, place, accent }) => {
  const L = useLook();
  const fs1 = FS1;
  const fs2 = FS2;
  const { w1, w2 } = tagSize(name, place);
  const left = (_w: number) => x;
  return (
    <g fontFamily={MONO} fontWeight={800}>
      <rect x={left(w1)} y={y} width={Math.max(w1, w2)} height={fs1 + 16 + fs2 + 12} rx={6} fill={L.tagBg} fillOpacity={0.94} stroke={L.tagEdge} strokeWidth={1.5} />
      <rect x={left(w1)} y={y} width={6} height={fs1 + 16 + fs2 + 12} rx={2} fill={accent} />
      <text x={left(w1) + 18} y={y + fs1 + 3} fontSize={fs1} fill={L.tagInk} letterSpacing={1}>
        {name.toUpperCase()}
      </text>
      <text x={left(w1) + 18} y={y + fs1 + 16 + fs2 + 1} fontSize={fs2} fill={L.tagSub ?? accent} fillOpacity={0.9} letterSpacing={1.5}>
        {place.toUpperCase()}
      </text>
    </g>
  );
};

type Box = { x: number; y: number; w: number; h: number };

/** Where a stamp or number lands: the first spot from a fixed list whose box (w by h, plus a margin) clears every
 * busy box, between the title area (y 380) and the captions (y 1440). Spots are the box's top-left corner, given as
 * [x, y] of the old fixed anchor (box at x + 16, y - 70). Falls back to the first spot when none is free. */
export const stampSpot = (width: number, xMax: number, w: number, h: number, busy: Box[]): [number, number] => {
  const mid = width / 2 - 100;
  const right = Math.max(16, Math.min(xMax, width) - 16 - w) - 16;
  const spots: [number, number][] = [
    [mid, 640], [mid, 480], [mid, 1240], [mid, 1000], [mid, 820], [60, 640], [right, 640], [60, 1100], [right, 1100],
  ];
  const m = 18;
  const free = ([sx, sy]: [number, number]) => {
    const a = { x: sx + 16 - m, y: sy - 70 - m, w: w + 2 * m, h: h + 2 * m };
    return !busy.some((b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h);
  };
  return spots.find(free) ?? spots[0];
};

/** Map pin: a white teardrop with a coloured core, point at (x, y). */
const Pin: React.FC<{ x: number; y: number; color: string; s?: number }> = ({ x, y, color, s = 1 }) => {
  const L = useLook();
  return (
    <g transform={`translate(${x},${y}) scale(${s})`}>
      <path d="M0,0 C-6,-12 -16,-20 -16,-32 A16,16 0 1 1 16,-32 C16,-20 6,-12 0,0 Z" fill={L.pinBody} stroke={L.pinEdge} strokeWidth={2} />
      <circle cx={0} cy={-32} r={7} fill={color} />
    </g>
  );
};

const flagColor = (place: string) => {
  const k = place.toLowerCase();
  if (/paris|france/.test(k)) return "#0055A4";
  if (/san francisco|united states|california|america/.test(k)) return "#B22234";
  if (/london|britain|uk/.test(k)) return "#CF142B";
  return "#E23B2F";
};

/** Pop-in on the spoken word: starts large, overshoots a touch under 1, settles (age in seconds). */
const popScale = (age: number) => (age < 0.1 ? 1.45 - (age / 0.1) * 0.53 : age < 0.22 ? 0.92 + ((age - 0.1) / 0.12) * 0.08 : 1);
/** A stamp drops from 2.2x, lands a hair small and springs to size, as the paper's ink stamp does. */
const stampScale = (age: number) => (age < 0.16 ? 2.2 - (age / 0.16) * 1.24 : age < 0.3 ? 0.96 + ((age - 0.16) / 0.14) * 0.04 : 1);

export const Globe: React.FC<Props> = ({ center, R, cy = 780, company, investors = [], arcs = [], labels = 1, investorLabels = 1, callout = 0, pulse = 0, dim = 0, layoutCam, outward = false, chain = false, width = W, cx: cxProp, tagMax, flags = true, groupRad = 0.002, vector = 0, tint = 0.16, landings = [], beats = [], grade, dimColor = C.bg0, raised = false }) => {
  const L = useLook();
  const look = L; // `L` is also each landing's name in the loop below
  const cx = cxProp ?? width / 2;
  const xMax = tagMax ?? width;
  // A flat map has no satellite texture to carry the frame, so it draws its own water and land (pastel look).
  const flat = !L.satellite;
  const showFlags = flags && L.flags;
  const proj = useMemo(
    () => geoOrthographic().scale(R).translate([cx, cy]).rotate([-center[0], -center[1]]).clipAngle(90).precision(0.3),
    [R, cx, cy, center[0], center[1]],
  );
  const path = geoPath(proj);
  const visible = (c: City) => geoDistance(center, ll(c)) < Math.PI / 2 - 0.02;
  const showStates = R > 1100;
  const stroke = Math.max(1, Math.min(2.5, R / 1000));

  // Countries in the story get a tint: the company's in green, investors' in gold/blue.
  const fills = useMemo(() => {
    const seen = new Map<string, { f: any; color: string }>();
    if (company) {
      const f = countryOf(company.city);
      if (f) seen.set(String(f.id), { f, color: L.companyLand });
    }
    investors.forEach((inv) => {
      const f = countryOf(inv.city);
      if (f && !seen.has(String(f.id))) seen.set(String(f.id), { f, color: inv.lead ? L.leadLand : L.otherLand });
    });
    return [...seen.values()];
  }, [company, investors, L]);

  // Tags: investors in the same city share one tag ("NVIDIA + AMD VENTURES"). Placement is solved once, at the
  // most crowded camera (layoutCam), so tags never jump between sides while the camera moves.
  const groups = useMemo(() => {
    const out: { city: City; name: string; color: string; company: boolean; w: number; h: number; hideFlag?: boolean }[] = [];
    investors.forEach((inv) => {
      const g = out.find((o) => !o.company && geoDistance(ll(o.city), ll(inv.city)) < groupRad);
      if (g) g.name = `${g.name} + ${inv.name}`;
      else out.push({ city: inv.city, name: inv.name, color: inv.lead ? L.lead : L.other, company: false, w: 0, h: 0 });
    });
    if (company) out.push({ city: company.city, name: company.name, color: L.money, company: true, w: 0, h: 0 });
    out.forEach((g) => Object.assign(g, tagSize(shortName(g.name), g.city.name)));
    return out;
  }, [company, investors, groupRad, L]);

  const offsets = useMemo(() => {
    const cam = layoutCam ?? { center, R, cy };
    const lp = geoOrthographic().scale(cam.R).translate([cx, cam.cy]).rotate([-cam.center[0], -cam.center[1]]).clipAngle(90);
    // A city out of sight from the layout camera (the camera travels to it later) is laid out as seen from its own
    // neighbourhood, and each such neighbourhood is shifted far off to the side so it never collides with another.
    const anchors: [number, number][] = [];
    const pts = groups.map((g) => {
      const p = geoDistance(cam.center, ll(g.city)) < Math.PI / 2 - 0.02 ? lp(ll(g.city)) : null;
      if (p) return p;
      let k = anchors.findIndex((a) => geoDistance(a, ll(g.city)) < 0.15);
      if (k < 0) k = anchors.push(ll(g.city)) - 1;
      const ap = geoOrthographic().scale(cam.R).translate([cx, cam.cy]).rotate([-anchors[k][0], -anchors[k][1]]).clipAngle(90);
      const q = ap(ll(g.city)) ?? [cx, cam.cy];
      return [q[0] + 10000 * (k + 1), q[1]] as [number, number];
    });
    const hit = (a: Box, b: Box) => a.x < b.x + b.w + 10 && b.x < a.x + a.w + 10 && a.y < b.y + b.h + 8 && b.y < a.y + a.h + 8;
    // Pins (and their flags) are obstacles too.
    const taken: Box[] = pts.map((p) => ({ x: p[0] - 32, y: p[1] - 116, w: 64, h: 116 }));
    // Company first so it gets the best spot, then leads, then the rest.
    const order = groups.map((g, i) => i).sort((a, b) => Number(groups[b].company) - Number(groups[a].company));
    const res: { dx: number; dy: number; side: string }[] = groups.map(() => ({ dx: 0, dy: 14, side: "below" }));
    for (const i of order) {
      const g = groups[i];
      const [x, y] = pts[i];
      const cands = [
        { side: "below", dx: -g.w / 2, dy: 14 },
        { side: "right", dx: 30, dy: -g.h / 2 - 24 },
        { side: "left", dx: -30 - g.w, dy: -g.h / 2 - 24 },
        { side: "below-right", dx: 10, dy: 30 },
        { side: "below-left", dx: -10 - g.w, dy: 30 },
        { side: "above", dx: -g.w / 2, dy: -60 - g.h },
        // Last resort: stack under the pin, one tag-height further down each time.
        ...[1, 2, 3, 4].map((k) => ({ side: `below${k + 1}`, dx: -g.w / 2, dy: 14 + k * (g.h + 16) })),
      ];
      const base = Math.floor(x / 10000) * 10000;
      const clampX = (bx: number) => base + Math.max(16, Math.min(xMax - 16 - g.w, bx - base));
      const own = (b: Box, j: number) => j === i && b === taken[j];
      let pick = cands[0];
      for (const c of cands) {
        const box = { x: clampX(x + c.dx), y: y + c.dy, w: g.w, h: g.h };
        if (!taken.some((b, j) => !own(b, j) && hit(box, b))) {
          pick = c;
          break;
        }
      }
      taken.push({ x: clampX(x + pick.dx), y: y + pick.dy, w: g.w, h: g.h });
      res[i] = pick;
    }
    return res;
  }, [groups, cx, xMax, layoutCam?.R, layoutCam?.cy, layoutCam?.center[0], layoutCam?.center[1]]);

  // Boxes that pin tags, pins and landing tags take at time t (seconds), for placing the stamp clear of them.
  // `all`: every pin tag that will show, even one still fading in. A stamp picks its spot once on its word and
  // holds it for 2.6 s, so a tag that pops in later landed under it (breakdown test, Dec 14: "1,000 YEARS IN A
  // YEAR" jammed against the ANDREESSEN HOROWITZ tag).
  const pinTagBoxes = (withPins = true, all = false): Box[] => {
    const out: Box[] = [];
    if (all || labels > 0.3) {
      groups.forEach((g, gi) => {
        if (!visible(g.city)) return;
        if (!all && !g.company && investorLabels <= 0.3) return;
        const p = proj(ll(g.city));
        if (!p) return;
        const off = offsets[gi];
        const tx = Math.max(16, Math.min(xMax - 16 - g.w, p[0] + off.dx));
        out.push({ x: tx, y: p[1] + off.dy, w: g.w, h: g.h });
        if (withPins) out.push({ x: p[0] - 32, y: p[1] - 116, w: 64, h: 116 });
      });
    }
    return out;
  };
  const occupied = (t: number): Box[] => {
    const out = pinTagBoxes(true, true);
    landings.forEach((L) => {
      const age = t - L.at;
      if (age < -2.6 || age > 2.4 || !visible(L.city)) return;
      const p = proj(ll(L.city));
      if (!p) return;
      const lw = tagSize(shortName(L.text), L.place).w;
      const lx = Math.max(16, Math.min(xMax - 16 - lw, p[0] + 18));
      out.push({ x: lx, y: p[1] - 78, w: lw, h: tagSize("", "").h });
      out.push({ x: p[0] - 32, y: p[1] - 60, w: 64, h: 60 });
    });
    return out;
  };

  const arcPaths = investors.map((inv, i) => {
    if (!company) return null;
    const t = Math.max(0, Math.min(1, arcs[i] ?? 0));
    if (t <= 0) return null;
    const next = chain && i < investors.length - 1 ? investors[i + 1].city : company.city;
    const from = chain || !outward ? ll(inv.city) : ll(company.city);
    const to = chain || !outward ? ll(next) : ll(inv.city);
    const interp = geoInterpolate(from, to);
    const n = 48;
    const coords: [number, number][] = [];
    for (let k = 0; k <= Math.ceil(n * t); k++) coords.push(interp(Math.min(t, k / n)) as [number, number]);
    return path({ type: "LineString", coordinates: coords });
  });

  const cp = company && visible(company.city) ? proj(ll(company.city)) : null;
  const flagFor = (c: City) => {
    const f = countryOf(c);
    return f && hasFlag(String(f.id)) ? String(f.id) : null;
  };

  return (
    <>
      {flat ? (
        <div style={{ position: "absolute", left: 0, top: 0, width, height: H, background: L.water }} />
      ) : (
        <Earth center={center} R={R} cy={cy} height={H} width={width} cx={cx} sat={grade?.sat} gain={grade?.gain} />
      )}
      <svg width={width} height={H} style={{ position: "absolute", inset: 0 }}>
        <defs>
          <radialGradient id="atmo" cx="50%" cy="50%" r="50%">
            <stop offset="88%" stopColor="#5FA8FF" stopOpacity={0} />
            <stop offset="100%" stopColor="#5FA8FF" stopOpacity={0.35} />
          </radialGradient>
          <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="6" result="b" />
            <feMerge>
              <feMergeNode in="b" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
          <filter id="lift" x="-10%" y="-10%" width="120%" height="130%">
            <feGaussianBlur stdDeviation="9" />
          </filter>
          <filter id="shadow" x="-20%" y="-20%" width="140%" height="140%">
            <feDropShadow dx="0" dy="6" stdDeviation="8" floodColor="#000" floodOpacity="0.6" />
          </filter>
        </defs>
        {!flat && <circle cx={cx} cy={cy} r={R * 1.04} fill="url(#atmo)" />}
        {(flat || vector > 0) && (
          <g opacity={flat ? 1 : vector}>
            <path d={path({ type: "Sphere" }) ?? ""} fill={L.water} />
            <path d={path(LAND) ?? ""} fill={L.land} />
          </g>
        )}
        {!raised && fills.map(({ f, color }, i) => {
          // motionmedialabs fills the countries in the story with their flags: the company's strongly, investors' lighter.
          const code = (ISO2 as Record<string, string>)[String(f.id)];
          const d = path(f) ?? "";
          if (!code || !showFlags || !d) return <path key={i} d={d} fill={color} fillOpacity={tint} stroke={color} strokeOpacity={0.9} strokeWidth={stroke * 1.6} />;
          // Size the flag to the mainland (the biggest polygon), so Alaska or overseas islands don't stretch it.
          const main = f.geometry?.type === "MultiPolygon"
            ? f.geometry.coordinates.map((c: any) => ({ type: "Polygon", coordinates: c })).reduce((a: any, b: any) => (geoArea(b) > geoArea(a) ? b : a))
            : f;
          const [[x0, y0], [x1, y1]] = path.bounds(main);
          const pid = `flag-${i}-${code}`;
          return (
            <g key={i}>
              <defs>
                <pattern id={pid} patternUnits="userSpaceOnUse" x={x0} y={y0} width={Math.max(1, x1 - x0)} height={Math.max(1, y1 - y0)}>
                  <image href={staticFile(`flags/${code}.svg`)} x={0} y={0} width={Math.max(1, x1 - x0)} height={Math.max(1, y1 - y0)} preserveAspectRatio="xMidYMid slice" />
                </pattern>
              </defs>
              <path d={d} fill={`url(#${pid})`} fillOpacity={i === 0 && company ? 0.8 : 0.5} stroke="#FFFFFF" strokeOpacity={0.9} strokeWidth={stroke * 1.6} />
            </g>
          );
        })}
        <path d={path(BORDERS) ?? ""} fill="none" stroke={L.border} strokeOpacity={L.borderOpacity} strokeWidth={flat ? stroke * 1.3 : stroke} />
        {showStates && <path d={path(US_STATES) ?? ""} fill="none" stroke={L.border} strokeOpacity={flat ? 0.6 : 0.18} strokeWidth={stroke * 0.7} />}
        {raised && fills.map(({ f, color }, i) => {
          const d = path(f);
          if (!d) return null;
          // Only the company's country is the hero: investors' countries get a quiet outline, so a huge investor
          // country (the US, most days) never outshouts a company from somewhere else.
          if (i > 0 || color !== L.companyLand) {
            return <path key={`r${i}`} d={d} fill={color} fillOpacity={flat ? 0.78 : 0.1} stroke={L.landEdge} strokeOpacity={flat ? 0.7 : 0.55} strokeWidth={Math.max(1.5, stroke * 1.2)} />;
          }
          if (flat) {
            // Pastel: the company's country is a flat raised shape, a hard offset shadow under it, no flag.
            return (
              <g key={`r${i}`}>
                <path d={d} fill={L.shade} fillOpacity={0.85} transform="translate(8,10)" />
                <path d={d} fill={color} stroke={L.landEdge} strokeWidth={Math.max(2.5, stroke * 2)} strokeLinejoin="round" transform="translate(0,-3)" />
              </g>
            );
          }
          const id = String(f.id);
          const [[x0, y0], [x1, y1]] = path.bounds(f);
          const bw = x1 - x0;
          const bh = y1 - y0;
          const fw = Math.max(bw, bh * 1.5);
          const clip = `raise-${i}-${id}`;
          return (
            <g key={`r${i}`}>
              <path d={d} fill="#000000" fillOpacity={0.6} transform="translate(0,12)" filter="url(#lift)" />
              <g transform="translate(0,-4)">
                <clipPath id={clip}>
                  <path d={d} />
                </clipPath>
                {hasFlag(id) ? (
                  <g clipPath={`url(#${clip})`} opacity={0.55}>
                    <Flag id={id} x={x0 + (bw - fw) / 2} y={y0 + (bh - (fw * 2) / 3) / 2} w={fw} />
                  </g>
                ) : (
                  <path d={d} fill={color} fillOpacity={0.4} />
                )}
                <path d={d} fill="none" stroke="#FFFFFF" strokeWidth={Math.max(2.5, stroke * 2)} strokeLinejoin="round" />
              </g>
            </g>
          );
        })}

        {arcPaths.map((d, i) =>
          d ? (
            <path key={i} d={d} fill="none" stroke={investors[i].lead ? L.arcLead : L.arcOther} strokeWidth={investors[i].lead ? 7 : 4} strokeLinecap="round" strokeDasharray={flat ? "2 14" : undefined} filter={flat ? undefined : "url(#glow)"} />
          ) : null,
        )}

        {cp && (() => {
          const ring = (pulse % 45) / 45;
          return (
            <g>
              <circle cx={cp[0]} cy={cp[1]} r={14 + ring * 50} fill="none" stroke={L.pulse} strokeOpacity={1 - ring} strokeWidth={4} />
              <circle cx={cp[0]} cy={cp[1]} r={12} fill={L.pulse} stroke={flat ? L.pinBody : undefined} strokeWidth={flat ? 4 : undefined} filter={flat ? undefined : "url(#glow)"} />
            </g>
          );
        })()}

        {labels > 0 && (
          <g opacity={labels}>
            {groups.map((g, gi) => {
              if (!visible(g.city)) return null;
              const gOp = g.company ? 1 : investorLabels;
              if (gOp <= 0.01) return null;
              const p = proj(ll(g.city))!;
              const off = offsets[gi];
              const fl = flagFor(g.city);
              const tx = Math.max(16, Math.min(xMax - 16 - g.w, p[0] + off.dx));
              // Flags sit above the pin; skip them where the caption line runs, or where the tag itself sits.
              const showFlag = showFlags && fl && off.side !== "above" && p[1] - 112 > 340 && !g.hideFlag;
              return (
                <g key={`g${gi}`} filter="url(#shadow)" opacity={gOp}>
                  {showFlag && <Flag id={fl!} x={p[0] - 30} y={p[1] - 112} />}
                  <Pin x={p[0]} y={p[1]} color={g.color} s={g.company ? 1.15 : 1} />
                  <Tag x={tx} y={p[1] + off.dy} name={shortName(g.name)} place={g.city.name} accent={g.color} />
                </g>
              );
            })}
          </g>
        )}

        {landings.map((L, i) => {
          const age = pulse / FPS - L.at;
          if (age < 0 || age > 2.4 || !visible(L.city)) return null;
          const p = proj(ll(L.city));
          if (!p) return null;
          const popIn = Math.min(1, age / 0.28);
          // The same name and place already stands as a pin tag: pulse the pin, never print the tag twice.
          const same = (a: string, b: string) => a.trim().toUpperCase() === b.trim().toUpperCase();
          // A shared tag ("DST GLOBAL PARTNERS + QUANTUMLIGHT") already names an investor landing in its city.
          const inGroup = (g: string, t: string) => same(g, t) || g.split(/\s+[+•·]\s+/).some((n) => same(n, t));
          const dup = labels > 0.3 && groups.some((g) => (g.company || investorLabels > 0.3) && same(g.city.name, L.place) && inGroup(g.name, L.text));
          const fade = age > 1.9 ? Math.max(0, (2.4 - age) / 0.5) : 1;
          // The tag is kept inside the frame (a three-investor landing near the edge ran off it).
          const lname = shortName(L.text);
          const lw = tagSize(lname, L.place).w;
          // It also steps clear of the pin tags (Isengard's YC landing tag printed over the ISENGARD tag in San
          // Francisco): right of the pin, then left, then below, then above, first one free.
          const lh = tagSize(lname, L.place).h;
          const tags = pinTagBoxes(false);
          const clampL = (x: number) => Math.max(16, Math.min(xMax - 16 - lw, x));
          const lcands: [number, number][] = [
            [clampL(p[0] + 18), p[1] - 78], [clampL(p[0] - 18 - lw), p[1] - 78],
            [clampL(p[0] - lw / 2), p[1] + 18], [clampL(p[0] - lw / 2), p[1] - 130 - lh],
          ];
          const lfree = ([x, y]: [number, number]) => !tags.some((b) => x < b.x + b.w + 10 && b.x < x + lw + 10 && y < b.y + b.h + 8 && b.y < y + lh + 8);
          const [lx, ly] = lcands.find(lfree) ?? lcands[0];
          return (
            <g key={`land${i}`} opacity={fade}>
              <g transform={`translate(${p[0]},${p[1]}) scale(${0.7 + 0.3 * popIn})`}>
                <Pin x={0} y={0} color={look.pulse} s={1.35} />
              </g>
              {!dup && (
                <g transform={`translate(${lx},${ly}) scale(${0.85 + 0.15 * popIn})`}>
                  <Tag x={0} y={0} name={lname} place={L.place} accent={look.money} />
                </g>
              )}
            </g>
          );
        })}

        {(() => {
          const t = pulse / FPS;
          const beat = [...beats].reverse().find((b) => t >= b.at && t < b.at + 2.6);
          if (!beat) return null;
          const age = t - beat.at;
          const city = beat.city;
          const p = city && visible(city) ? proj(ll(city)) : null;
          // Numbers and stamps belong to the deal, not a pin, and the camera can have the pin out of frame when the
          // word lands (Blue Origin's $140B+ stamp fell while the camera swung east of Kent): they land in one fixed
          // spot, high in the middle of the frame, so they never jump or fall off the edge.
          // That spot is moved when a pin tag, pin or landing tag already sits there (Adonis's $40M SERIES C stamp
          // landed on the BLING CAPITAL tag over New York): the first free spot from a fixed list wins, so it
          // still never jumps while it shows.
          const bw = beat.kind === "tag" ? Math.max(130, beat.text.length * 19 + 34) + 14 : Math.max(120, beat.text.length * 16 + 24);
          const bh = beat.kind === "tag" ? 72 + bw * 0.14 : 48;
          const busy = occupied(beat.at);
          const spot = stampSpot(width, xMax, bw, bh, busy);
          const feature = city ? countryOf(city) : undefined;
          const count = beat.kind === "count" && beat.value
            ? Math.round(Math.min(1, age / 0.8) * beat.value)
            : null;
          return (
            <g>
              {beat.kind === "fill" && feature ? <path d={path(feature) ?? ""} fill={flat ? L.stamp : flagColor(beat.place || beat.text)} fillOpacity={0.5} /> : null}
              {p && beat.kind === "callout" ? (
                <circle cx={p[0]} cy={p[1]} r={36 + (age % 0.8) * 28} fill="none" stroke={flat ? L.stamp : flagColor(beat.place || "")} strokeWidth={4} strokeDasharray="10 7" />
              ) : null}
              {beat.kind === "count" ? (
                // A number pops in on its word: in large, overshoots, settles (no count-up, which reads wrong when paused).
                <g transform={`translate(${spot[0] + 16},${spot[1] - 64}) scale(${popScale(age)})`} opacity={Math.min(1, age / 0.06)}>
                  <rect x={0} y={0} width={Math.max(120, beat.text.length * 16 + 24)} height={48} rx={8} fill={L.countBg} />
                  <text x={12} y={32} fontFamily={MONO} fontWeight={800} fontSize={26} fill={L.countInk}>
                    {count !== null ? `${count}` : beat.text}
                  </text>
                </g>
              ) : null}
              {beat.kind === "tag" ? (
                // A red rubber stamp that slams down on its word.
                <g transform={`translate(${spot[0] + 16},${spot[1] - 70}) rotate(-8) scale(${stampScale(age)})`} opacity={Math.min(1, age / 0.05)}>
                  <rect x={0} y={0} width={Math.max(130, beat.text.length * 19 + 34)} height={58} rx={6} fill={flat ? L.tagBg : "rgba(255,255,255,0.08)"} stroke={L.stamp} strokeWidth={5} />
                  <rect x={-7} y={-7} width={Math.max(130, beat.text.length * 19 + 34) + 14} height={72} rx={9} fill="none" stroke={L.stamp} strokeWidth={2} />
                  <text x={17} y={41} fontFamily={MONO} fontWeight={900} fontSize={31} letterSpacing={1.5} fill={L.stamp}>
                    {beat.text.toUpperCase()}
                  </text>
                </g>
              ) : null}
            </g>
          );
        })()}

        {dim > 0 && <rect x={0} y={0} width={width} height={H} fill={dimColor} opacity={dim} />}

        {/* Callout card: the company's logo, framed like a newsroom portrait, top right during the deal scene. */}
        {callout > 0 && company?.logo && (() => {
          const size = 170;
          // Top right, beside the deal number (which shrinks to leave room for it).
          const x = width - size - 70;
          const y = 390;
          return (
            <g opacity={callout} transform={`translate(0, ${(1 - callout) * 30})`} filter="url(#shadow)">
              <rect x={x - 6} y={y - 6} width={size + 12} height={size + 12} fill="#FFFFFF" />
              <image href={staticFile(company.logo)} x={x + 12} y={y + 12} width={size - 24} height={size - 24} preserveAspectRatio="xMidYMid meet" />
              <Tag x={x - 6} y={y + size + 12} name={company.name} place={company.city.name} accent={L.money} />
            </g>
          );
        })()}

      </svg>
    </>
  );
};
