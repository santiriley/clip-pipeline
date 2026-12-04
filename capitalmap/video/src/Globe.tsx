import React, { useMemo } from "react";
import { geoDistance, geoGraticule10, geoInterpolate, geoOrthographic, geoPath } from "d3-geo";
import { BORDERS, LAND, US_STATES, ll } from "./geo";
import { C, FONT, W } from "./theme";
import { City, Investor } from "./types";

type Props = {
  center: [number, number];
  R: number;
  cy?: number;
  company?: { name: string; city: City };
  investors?: Investor[];
  /** 0..1 per investor: how much of each arc is drawn. */
  arcs?: number[];
  labels?: boolean;
  pulse?: number; // frame counter for the company pulse
  dim?: number; // 0..1 darken overlay
};

const GRAT = geoGraticule10();

export const Globe: React.FC<Props> = ({ center, R, cy = 780, company, investors = [], arcs = [], labels = true, pulse = 0, dim = 0 }) => {
  const proj = useMemo(
    () => geoOrthographic().scale(R).translate([W / 2, cy]).rotate([-center[0], -center[1]]).clipAngle(90).precision(0.3),
    [R, cy, center[0], center[1]],
  );
  const path = geoPath(proj);
  const visible = (c: City) => geoDistance(center, ll(c)) < Math.PI / 2 - 0.02;
  const showStates = R > 1400;
  const stroke = Math.max(1, Math.min(3, R / 900));

  const arcPaths = investors.map((inv, i) => {
    if (!company) return null;
    const t = Math.max(0, Math.min(1, arcs[i] ?? 0));
    if (t <= 0) return null;
    const interp = geoInterpolate(ll(inv.city), ll(company.city));
    const n = 48;
    const coords: [number, number][] = [];
    for (let k = 0; k <= Math.ceil(n * t); k++) coords.push(interp(Math.min(t, k / n)) as [number, number]);
    const d = path({ type: "LineString", coordinates: coords });
    return d;
  });

  return (
    <svg width={W} height={1920} style={{ position: "absolute", inset: 0 }}>
      <defs>
        <radialGradient id="ocean" cx="40%" cy="35%" r="75%">
          <stop offset="0%" stopColor="#10243F" />
          <stop offset="100%" stopColor={C.ocean} />
        </radialGradient>
        <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
          <feGaussianBlur stdDeviation="6" result="b" />
          <feMerge>
            <feMergeNode in="b" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>
      <path d={path({ type: "Sphere" }) ?? ""} fill="url(#ocean)" stroke={C.landEdge} strokeWidth={2} />
      <path d={path(GRAT) ?? ""} fill="none" stroke={C.grid} strokeWidth={1} />
      <path d={path(LAND) ?? ""} fill={C.land} />
      <path d={path(BORDERS) ?? ""} fill="none" stroke={C.landEdge} strokeWidth={stroke} />
      {showStates && <path d={path(US_STATES) ?? ""} fill="none" stroke={C.landEdge} strokeOpacity={0.6} strokeWidth={stroke * 0.7} />}

      {arcPaths.map((d, i) =>
        d ? (
          <path
            key={i}
            d={d}
            fill="none"
            stroke={investors[i].lead ? C.lead : C.other}
            strokeWidth={investors[i].lead ? 7 : 4}
            strokeLinecap="round"
            filter="url(#glow)"
          />
        ) : null,
      )}

      {investors.map((inv, i) => {
        if (!visible(inv.city)) return null;
        const p = proj(ll(inv.city));
        if (!p) return null;
        const col = inv.lead ? C.lead : C.other;
        return <circle key={i} cx={p[0]} cy={p[1]} r={inv.lead ? 11 : 8} fill={col} stroke={C.bg0} strokeWidth={3} />;
      })}

      {company && visible(company.city) && (() => {
        const p = proj(ll(company.city))!;
        const ring = (pulse % 45) / 45;
        return (
          <g>
            <circle cx={p[0]} cy={p[1]} r={16 + ring * 50} fill="none" stroke={C.money} strokeOpacity={1 - ring} strokeWidth={4} />
            <circle cx={p[0]} cy={p[1]} r={16} fill={C.money} filter="url(#glow)" />
          </g>
        );
      })()}

      {labels &&
        investors.map((inv, i) => {
          if (!visible(inv.city) || (arcs[i] ?? 0) < 0.05) return null;
          const p = proj(ll(inv.city))!;
          const col = inv.lead ? C.lead : C.other;
          const up = i % 2 === 0;
          const op = Math.min(1, (arcs[i] ?? 0) * 3);
          // An investor next door to the company gets its label pushed to the left so the two don't collide.
          const near = company ? geoDistance(ll(inv.city), ll(company.city)) < 0.06 : false;
          const lx = near ? p[0] - 40 : p[0];
          const anchor = near ? "end" : "middle";
          const ny = near ? -40 : up ? -30 : 52;
          const cyOff = near ? -84 : up ? -74 : 90;
          return (
            <g key={`l${i}`} opacity={op}>
              <text
                x={lx}
                y={p[1] + ny}
                textAnchor={anchor}
                fontFamily={FONT}
                fontWeight={800}
                fontSize={36}
                fill={col}
                stroke={C.bg0}
                strokeWidth={8}
                paintOrder="stroke"
              >
                {inv.name}
              </text>
              <text
                x={lx}
                y={p[1] + cyOff}
                textAnchor={anchor}
                fontFamily={FONT}
                fontWeight={600}
                fontSize={26}
                fill={C.muted}
                stroke={C.bg0}
                strokeWidth={6}
                paintOrder="stroke"
              >
                {inv.city.name}
              </text>
            </g>
          );
        })}

      {labels && company && visible(company.city) && (() => {
        const p = proj(ll(company.city))!;
        return (
          <text x={p[0]} y={p[1] + 70} textAnchor="middle" fontFamily={FONT} fontWeight={900} fontSize={46} fill={C.money} stroke={C.bg0} strokeWidth={9} paintOrder="stroke">
            {company.name}
          </text>
        );
      })()}

      {dim > 0 && <rect x={0} y={0} width={W} height={1920} fill={C.bg0} opacity={dim} />}
    </svg>
  );
};
