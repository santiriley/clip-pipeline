import React from "react";

// Simplified flags for the countries Capital Map covers (US, Canada, Europe, Israel), keyed by ISO 3166 numeric id,
// which is what world-atlas uses. Drawn at 60x40; anything not listed falls back to a plain pin.
type Tri = { v?: string[]; h?: string[] };
const TRI: Record<string, Tri> = {
  "250": { v: ["#0055A4", "#FFFFFF", "#EF4135"] }, // France
  "380": { v: ["#009246", "#FFFFFF", "#CE2B37"] }, // Italy
  "372": { v: ["#169B62", "#FFFFFF", "#FF883E"] }, // Ireland
  "056": { v: ["#000000", "#FDDA24", "#EF3340"] }, // Belgium
  "276": { h: ["#000000", "#DD0000", "#FFCE00"] }, // Germany
  "528": { h: ["#AE1C28", "#FFFFFF", "#21468B"] }, // Netherlands
  "040": { h: ["#ED2939", "#FFFFFF", "#ED2939"] }, // Austria
  "233": { h: ["#0072CE", "#000000", "#FFFFFF"] }, // Estonia
  "440": { h: ["#FDB913", "#006A44", "#C1272D"] }, // Lithuania
  "616": { h: ["#FFFFFF", "#DC143C"] }, // Poland
  "804": { h: ["#0057B7", "#FFD700"] }, // Ukraine
  "724": { h: ["#AA151B", "#F1BF00", "#F1BF00", "#AA151B"] }, // Spain (approx.)
  "442": { h: ["#EF3340", "#FFFFFF", "#00A3E0"] }, // Luxembourg
};
// Nordic crosses: background, cross, optional inner cross.
const NORDIC: Record<string, string[]> = {
  "752": ["#006AA7", "#FECC00"], // Sweden
  "208": ["#C8102E", "#FFFFFF"], // Denmark
  "246": ["#FFFFFF", "#002F6C"], // Finland
  "578": ["#BA0C2F", "#FFFFFF", "#00205B"], // Norway
};

export const hasFlag = (id?: string) => !!id && (id in TRI || id in NORDIC || ["840", "826", "124", "756", "376", "620"].includes(id));

export const Flag: React.FC<{ id: string; x: number; y: number; w?: number }> = ({ id, x, y, w = 60 }) => {
  const h = (w * 2) / 3;
  const body = (() => {
    if (TRI[id]?.v) {
      const c = TRI[id].v!;
      return c.map((col, i) => <rect key={i} x={(i * w) / c.length} y={0} width={w / c.length + 0.5} height={h} fill={col} />);
    }
    if (TRI[id]?.h) {
      const c = TRI[id].h!;
      return c.map((col, i) => <rect key={i} x={0} y={(i * h) / c.length} width={w} height={h / c.length + 0.5} fill={col} />);
    }
    if (NORDIC[id]) {
      const [bg, cross, inner] = NORDIC[id];
      const t = h * 0.22;
      const cx = w * 0.36;
      return (
        <>
          <rect width={w} height={h} fill={bg} />
          <rect x={cx - t / 2} width={t} height={h} fill={cross} />
          <rect y={h / 2 - t / 2} width={w} height={t} fill={cross} />
          {inner && <rect x={cx - t / 4} width={t / 2} height={h} fill={inner} />}
          {inner && <rect y={h / 2 - t / 4} width={w} height={t / 2} fill={inner} />}
        </>
      );
    }
    switch (id) {
      case "840": // United States
        return (
          <>
            {Array.from({ length: 13 }, (_, i) => (
              <rect key={i} y={(i * h) / 13} width={w} height={h / 13 + 0.3} fill={i % 2 ? "#FFFFFF" : "#B22234"} />
            ))}
            <rect width={w * 0.42} height={(h * 7) / 13} fill="#3C3B6E" />
            {Array.from({ length: 12 }, (_, i) => (
              <circle key={`s${i}`} cx={w * 0.05 + (i % 4) * w * 0.1} cy={h * 0.08 + Math.floor(i / 4) * h * 0.16} r={w * 0.016} fill="#FFFFFF" />
            ))}
          </>
        );
      case "826": // United Kingdom
        return (
          <>
            <rect width={w} height={h} fill="#012169" />
            <path d={`M0,0 L${w},${h} M${w},0 L0,${h}`} stroke="#FFFFFF" strokeWidth={h * 0.2} />
            <path d={`M0,0 L${w},${h} M${w},0 L0,${h}`} stroke="#C8102E" strokeWidth={h * 0.07} />
            <path d={`M${w / 2},0 V${h} M0,${h / 2} H${w}`} stroke="#FFFFFF" strokeWidth={h * 0.33} />
            <path d={`M${w / 2},0 V${h} M0,${h / 2} H${w}`} stroke="#C8102E" strokeWidth={h * 0.2} />
          </>
        );
      case "124": // Canada
        return (
          <>
            <rect width={w} height={h} fill="#FFFFFF" />
            <rect width={w / 4} height={h} fill="#D80621" />
            <rect x={(w * 3) / 4} width={w / 4} height={h} fill="#D80621" />
            <path d={`M${w / 2},${h * 0.18} L${w * 0.58},${h * 0.5} L${w * 0.66},${h * 0.44} L${w * 0.6},${h * 0.7} L${w * 0.4},${h * 0.7} L${w * 0.34},${h * 0.44} L${w * 0.42},${h * 0.5} Z`} fill="#D80621" />
          </>
        );
      case "756": // Switzerland
        return (
          <>
            <rect width={w} height={h} fill="#DA291C" />
            <rect x={w / 2 - h * 0.1} y={h * 0.2} width={h * 0.2} height={h * 0.6} fill="#FFFFFF" />
            <rect x={w / 2 - h * 0.3} y={h * 0.4} width={h * 0.6} height={h * 0.2} fill="#FFFFFF" />
          </>
        );
      case "376": // Israel
        return (
          <>
            <rect width={w} height={h} fill="#FFFFFF" />
            <rect y={h * 0.12} width={w} height={h * 0.13} fill="#0038B8" />
            <rect y={h * 0.75} width={w} height={h * 0.13} fill="#0038B8" />
            <path d={`M${w / 2},${h * 0.32} L${w * 0.58},${h * 0.62} L${w * 0.42},${h * 0.62} Z M${w / 2},${h * 0.68} L${w * 0.42},${h * 0.38} L${w * 0.58},${h * 0.38} Z`} fill="none" stroke="#0038B8" strokeWidth={2} />
          </>
        );
      case "620": // Portugal
        return (
          <>
            <rect width={w} height={h} fill="#FF0000" />
            <rect width={w * 0.4} height={h} fill="#006600" />
            <circle cx={w * 0.4} cy={h / 2} r={h * 0.18} fill="#FFCC00" />
          </>
        );
    }
    return null;
  })();
  return (
    <g transform={`translate(${x},${y})`}>
      <rect x={-3} y={-3} width={w + 6} height={h + 6} rx={3} fill="#0B0B0B" />
      <svg width={w} height={h} viewBox={`0 0 ${w} ${h}`} overflow="hidden">
        {body}
      </svg>
    </g>
  );
};
