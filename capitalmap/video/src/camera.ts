import { Easing, interpolate } from "remotion";
import { geoDistance, geoInterpolate, geoOrthographic } from "d3-geo";
import { coverR, ll } from "./geo";
import { FPS } from "./theme";
import { City } from "./types";

/**
 * The map-scene camera, as one planned shot list instead of a drifting globe.
 *
 * Santi on the Dec 11 test: "the globe constantly shifting is a bit dizzying, and the lines from Germany and France
 * leave SF but we don't follow". So the camera holds still unless it is going somewhere, and when an arc draws, the
 * camera rides with the arc head from the investors' city to the company. Far-away investors get a cut to their city
 * (a whip across half the planet is what made it dizzying), nearby ones a short pan.
 */

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;
const ease = Easing.inOut(Easing.cubic);
// Rides use a sine ease: its top speed is half the cubic's, so a crossing of the Atlantic never whips.
const glide = Easing.inOut(Easing.sin);

/** City-level zoom: a country fills the frame, its raised flag is readable. */
export const NEAR_R = 2600;
/** Investors spread wider than this (radians, ~34 deg) have no useful single shot: the home city is the region. */
export const WIDE = 0.6;
/** Closer than this (~2,200 km), the camera pans to the investors instead of cutting. */
const PAN = 0.35;

export type Trip = { city: City; members: number[]; d: number; from: number; hold: number; ride: number };
export type Shot = { center: [number, number]; R: number };

const GENERIC = new Set(["ventures", "venture", "capital", "partners", "fund", "funds", "group", "labs", "holdings", "management", "investments", "the", "and"]);
const norm = (w: string) => w.toLowerCase().replace(/[^a-z0-9]/g, "");

/**
 * Investors grouped by neighbourhood (SF, Menlo Park and Santa Clara are one trip). Each trip starts just before the
 * narration first names one of its investors or its city, so the camera lands on San Francisco as the voice says
 * it; trips nobody names follow, leads first. Without word timings (or if the timed plan overruns the scene), the
 * trips share the scene in equal slots.
 */
export const planTrips = (home: City, pins: { city: City; lead: boolean; name?: string }[], sceneSec: number, words: { text: string; start: number }[] = []): Trip[] => {
  const groups: { city: City; members: number[]; lead: boolean; tokens: Set<string>; at: number | null }[] = [];
  pins.forEach((p, i) => {
    const toks = `${p.name ?? ""} ${p.city.name}`.split(/[\s,()/+&-]+/).map(norm).filter((t) => t.length >= 4 && !GENERIC.has(t));
    const g = groups.find((x) => geoDistance(ll(x.city), ll(p.city)) < 0.12);
    if (g) {
      g.members.push(i);
      g.lead = g.lead || p.lead;
      toks.forEach((t) => g.tokens.add(t));
    } else groups.push({ city: p.city, members: [i], lead: p.lead, tokens: new Set(toks), at: null });
  });
  for (const g of groups) {
    const w = words.find((x) => g.tokens.has(norm(x.text)));
    g.at = w ? w.start : null;
  }
  groups.sort((a, b) => (a.at ?? 1e9) - (b.at ?? 1e9) || Number(b.lead) - Number(a.lead));
  const n = Math.max(1, groups.length);
  // A trip gets at most 3.6 s, so the scene ends on a steady shot of the company.
  const start = 0.5;
  const slot = Math.min(3.6, Math.max(1.4, (sceneSec * 0.88 - start) / n));
  const make = (g: (typeof groups)[number], from: number): Trip => ({
    city: g.city,
    members: g.members,
    d: geoDistance(ll(g.city), ll(home)),
    from,
    hold: slot * 0.34,
    ride: slot * 0.58,
  });
  // Forward: each trip waits for its name. Backward: a late trip pulls earlier ones forward so all fit the scene.
  let cursor = start;
  const froms = groups.map((g) => {
    const from = Math.max(cursor, g.at !== null ? g.at - 0.35 : cursor);
    cursor = from + slot;
    return from;
  });
  let limit = sceneSec * 0.97;
  for (let k = froms.length - 1; k >= 0; k--) {
    froms[k] = Math.min(froms[k], limit - slot);
    limit = froms[k];
  }
  if (froms[0] >= start - 1e-6) return groups.map((g, k) => make(g, froms[k]));
  return groups.map((g, k) => make(g, start + k * slot));
};

/** Zoom that shows a stretch of globe `ang` radians across in a 1080-wide frame. */
const fitR = (ang: number) => 420 / Math.sin(Math.min(Math.PI / 2, Math.max(0.02, ang / 2)));

/**
 * Where the camera is `t` seconds into the map scene, and how much of each investor's arc is drawn.
 * `rest` is the home shot the scene starts from and returns to (so the hand-off to the hook and deal is seamless).
 */
export const mapCamera = (t: number, home: City, trips: Trip[], rest: Shot, cy: number, investors: number) => {
  const arcs = new Array(investors).fill(0);
  let shot: Shot = rest;
  const homeLL = ll(home);
  for (const tr of trips) {
    const t0 = tr.from;
    const t1 = t0 + tr.hold;
    const t2 = t1 + tr.ride;
    const city = ll(tr.city);
    const local = tr.d < 0.05;
    if (t >= t2) {
      tr.members.forEach((i) => (arcs[i] = 1));
      continue;
    }
    if (t < t0) break;
    const far = Math.max(coverR(cy), Math.min(rest.R, fitR(tr.d)));
    const near = Math.max(rest.R, Math.min(NEAR_R, fitR(0.12)));
    if (local) {
      // Investors in the company's own city: no trip, the arc is a short line drawn on the home shot.
      const u = interpolate(t, [t0, t2], [0, 1], { ...clamp, easing: ease });
      tr.members.forEach((i) => (arcs[i] = u));
      shot = rest;
      break;
    }
    if (t < t1) {
      // Arrive at the investors' city: a pan when it is close, a cut with a small settle when it is far.
      const u = (t - t0) / Math.max(0.01, tr.hold);
      if (tr.d < PAN) {
        const v = ease(Math.min(1, u / 0.6));
        const c = geoInterpolate(homeLL, city)(v) as [number, number];
        shot = { center: c, R: Math.exp(interpolate(v, [0, 1], [Math.log(rest.R), Math.log(near)])) * (1 + 0.025 * u) };
      } else {
        const settle = interpolate(t - t0, [0, 0.35], [1.07, 1], { ...clamp, easing: Easing.out(Easing.cubic) });
        shot = { center: city, R: near * settle * (1 + 0.025 * u) };
      }
      break;
    }
    // Ride the arc: the camera centre is the arc head, so the line is always drawing in the middle of the frame.
    // It pulls back while crossing the ocean and lands at the home shot's zoom.
    const v = glide(Math.min(1, (t - t1) / Math.max(0.01, tr.ride)));
    tr.members.forEach((i) => (arcs[i] = v));
    const head = geoInterpolate(city, homeLL)(v) as [number, number];
    const out = Math.sin(Math.PI * v);
    const base = Math.exp(interpolate(v, [0, 1], [Math.log(near * 1.025), Math.log(rest.R)]));
    shot = { center: head, R: Math.exp(Math.log(base) * (1 - out * 0.85) + Math.log(far) * out * 0.85) };
    // Ease the centre off the exact arc head as it lands, so it settles on the home shot's framing.
    const land = v * v * v;
    shot.center = geoInterpolate(head, rest.center)(land) as [number, number];
    break;
  }
  return { shot, arcs };
};

/** Screen position of a city for a camera, or the frame centre line when it is behind the globe. */
export const screenOf = (city: City, center: [number, number], R: number, cy: number): [number, number] => {
  const proj = geoOrthographic().scale(R).translate([540, cy]).rotate([-center[0], -center[1]]).clipAngle(90);
  const p = geoDistance(center, ll(city)) < Math.PI / 2 - 0.02 ? proj(ll(city)) : null;
  return p ? [p[0], p[1]] : [540, cy];
};

export const secs = (frames: number) => frames / FPS;
