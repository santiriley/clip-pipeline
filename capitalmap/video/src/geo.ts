import { geoCentroid, geoContains, geoDistance } from "d3-geo";
import { feature, mesh } from "topojson-client";
import type { FeatureCollection, MultiLineString } from "geojson";
// eslint-disable-next-line @typescript-eslint/ban-ts-comment
// @ts-ignore json without types
import world from "world-atlas/countries-50m.json";
// @ts-ignore json without types
import us from "us-atlas/states-10m.json";
import { City } from "./types";

export const LAND = feature(world as any, (world as any).objects.countries) as unknown as FeatureCollection;
export const BORDERS = mesh(world as any, (world as any).objects.countries, (a: any, b: any) => a !== b) as MultiLineString;
export const US_STATES = mesh(us as any, (us as any).objects.states, (a: any, b: any) => a !== b) as MultiLineString;

export const ll = (c: City): [number, number] => [c.lon, c.lat];

/**
 * Radius that keeps the globe disc over every corner of the frame, so the edge and the black
 * around it never show. 470 was wide enough to show space around the disc.
 */
export const coverR = (cy: number, height = 1920, width = 1080): number => {
  const cx = width / 2;
  const corners: [number, number][] = [[0, 0], [width, 0], [0, height], [width, height]];
  return Math.max(...corners.map(([x, y]) => Math.hypot(x - cx, y - cy))) + 24;
};

/** Camera that fits every point, never wider than a full-frame disc. */
export const fitCamera = (cities: City[]) => {
  const pts = cities.map(ll);
  const center = geoCentroid({ type: "MultiPoint", coordinates: pts }) as [number, number];
  const theta = Math.max(0.012, ...pts.map((p) => geoDistance(center, p)));
  const R = Math.min(4200, Math.max(coverR(960), 380 / Math.sin(Math.min(theta, Math.PI / 2))));
  return { center, R, spread: theta };
};

/** Interpolate longitude the short way round. */
export const lerpLonLat = (a: [number, number], b: [number, number], t: number): [number, number] => {
  let dl = b[0] - a[0];
  if (dl > 180) dl -= 360;
  if (dl < -180) dl += 360;
  return [a[0] + dl * t, a[1] + (b[1] - a[1]) * t];
};

export const COUNTRIES = LAND.features;

/** The world-atlas country (ISO numeric id + feature) a city sits in, if any. */
const countryCache = new Map<string, (typeof COUNTRIES)[number] | undefined>();
export const countryOf = (c: City) => {
  const k = `${c.lat},${c.lon}`;
  if (!countryCache.has(k)) countryCache.set(k, COUNTRIES.find((f) => geoContains(f as any, ll(c))));
  return countryCache.get(k);
};
