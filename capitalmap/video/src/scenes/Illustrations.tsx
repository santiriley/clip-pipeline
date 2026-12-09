import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";

/**
 * Capital Map house illustrations: flat vector scenes drawn in code (1920x1080), in the brand palette,
 * with parts that move. Faceless figures only: real people are shown with real photos, never drawn.
 */

export const P = {
  night: "#081627",
  sky: "#0D2440",
  navy: "#12304F",
  wall: "#173A5C",
  wall2: "#1D4670",
  teal: "#1E5F74",
  green: "#3DDC97",
  mint: "#7FEBBB",
  cream: "#F2E9D8",
  lamp: "#FFC24B",
  skin: "#C98E6B",
  ink: "#06101C",
};

const clamp = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/** A faceless figure seen from behind or the side: head, shoulders, an arm that can move. */
const Figure: React.FC<{ x: number; y: number; s?: number; shirt: string; hair: string; arm?: number; flip?: boolean }> = ({ x, y, s = 1, shirt, hair, arm = 0, flip }) => (
  <g transform={`translate(${x} ${y}) scale(${flip ? -s : s} ${s})`}>
    {/* body */}
    <path d="M -70 0 Q -80 -150 0 -170 Q 80 -150 70 0 Z" fill={shirt} />
    {/* neck + head */}
    <rect x={-14} y={-196} width={28} height={30} fill={P.skin} />
    <ellipse cx={0} cy={-232} rx={44} ry={50} fill={P.skin} />
    {/* seen from behind: the hair covers the head, ears show */}
    <ellipse cx={-44} cy={-228} rx={9} ry={14} fill={P.skin} />
    <ellipse cx={44} cy={-228} rx={9} ry={14} fill={P.skin} />
    <path d="M -46 -222 Q -50 -292 0 -290 Q 50 -292 46 -222 Q 40 -196 0 -194 Q -40 -196 -46 -222 Z" fill={hair} />
    {/* arm reaching forward to the bench */}
    <g transform={`rotate(${-128 + arm} 50 -130)`}>
      <rect x={40} y={-140} width={34} height={120} rx={16} fill={shirt} />
      <circle cx={57} cy={-18} r={17} fill={P.skin} />
    </g>
  </g>
);

/** 1976: a suburban garage at night, door half up, two founders at a bench with an early computer. */
export const Garage: React.FC = () => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = f / fps;
  const door = interpolate(f, [0, 2.4 * fps], [0, 1], { ...clamp, easing: (x) => 1 - Math.pow(1 - x, 3) });
  const lampGlow = 0.55 + 0.08 * Math.sin(t * 2.1) + 0.04 * Math.sin(t * 7.3);
  const typed = Math.floor(t * 9);
  const lines = ["10 PRINT \"HELLO\"", "20 GOTO 10", "RUN", "HELLO", "HELLO", "HELLO"];
  // Camera: starts on the house, pushes into the garage as the door rolls up.
  const push = interpolate(f, [0, 5 * fps], [1.05, 1.45], { ...clamp, easing: (x) => x * x * (3 - 2 * x) });
  return (
    <AbsoluteFill style={{ background: P.night }}>
      <svg viewBox="0 0 1920 1080" width="100%" height="100%" style={{ transform: `scale(${push})`, transformOrigin: "40% 76%" }}>
        {/* sky + stars + moon */}
        <rect width={1920} height={1080} fill={P.sky} />
        {Array.from({ length: 40 }).map((_, i) => {
          const sx = (i * 397) % 1920;
          const sy = (i * 151) % 360;
          const tw = 0.4 + 0.6 * Math.abs(Math.sin(t * 1.3 + i));
          return <circle key={i} cx={sx} cy={sy} r={i % 5 === 0 ? 2.6 : 1.6} fill={P.cream} opacity={tw * 0.8} />;
        })}
        <circle cx={1650} cy={150} r={58} fill={P.cream} opacity={0.9} />
        <circle cx={1672} cy={138} r={56} fill={P.sky} />
        {/* hills + palm silhouettes */}
        <path d="M 0 560 Q 300 470 640 540 T 1300 520 T 1920 540 L 1920 1080 L 0 1080 Z" fill={P.navy} />
        <g fill={P.ink} opacity={0.9}>
          <rect x={1540} y={330} width={14} height={250} />
          <path d="M 1547 330 q -90 -10 -130 40 q 70 -30 130 -30 q -40 -60 -110 -60 q 80 0 110 50 q 20 -70 100 -80 q -70 30 -90 80 q 70 -20 140 10 q -80 -10 -150 0 Z" />
        </g>
        {/* house + garage */}
        <path d="M 230 520 L 760 330 L 1290 520 Z" fill={P.wall2} />
        <rect x={260} y={515} width={1000} height={470} fill={P.wall} />
        <rect x={330} y={590} width={860} height={395} fill={P.ink} />
        {/* inside the garage: back wall lit by the lamp */}
        <defs>
          <radialGradient id="lampLight" cx="62%" cy="55%" r="60%">
            <stop offset="0%" stopColor={P.lamp} stopOpacity={lampGlow} />
            <stop offset="45%" stopColor={P.lamp} stopOpacity={lampGlow * 0.25} />
            <stop offset="100%" stopColor={P.lamp} stopOpacity={0} />
          </radialGradient>
          <radialGradient id="crt" cx="50%" cy="50%" r="60%">
            <stop offset="0%" stopColor={P.green} stopOpacity={0.55} />
            <stop offset="100%" stopColor={P.green} stopOpacity={0} />
          </radialGradient>
        </defs>
        <rect x={330} y={590} width={860} height={395} fill="#132C46" />
        <rect x={330} y={590} width={860} height={395} fill="url(#lampLight)" />
        {/* pegboard + shelves */}
        <rect x={380} y={630} width={260} height={150} fill="#1A3A58" />
        {Array.from({ length: 24 }).map((_, i) => <circle key={i} cx={398 + (i % 8) * 32} cy={650 + Math.floor(i / 8) * 45} r={3} fill={P.ink} opacity={0.6} />)}
        <rect x={900} y={650} width={240} height={10} fill={P.cream} opacity={0.35} />
        <rect x={920} y={612} width={50} height={38} fill={P.teal} />
        <rect x={985} y={620} width={36} height={30} fill={P.cream} opacity={0.5} />
        <rect x={1040} y={606} width={70} height={44} fill={P.teal} opacity={0.8} />
        {/* bike on the wall */}
        <g stroke={P.cream} strokeOpacity={0.35} strokeWidth={6} fill="none">
          <circle cx={700} cy={720} r={42} />
          <circle cx={820} cy={720} r={42} />
          <path d="M 700 720 L 750 670 L 820 720 M 750 670 L 790 670" />
        </g>
        {/* bench */}
        <rect x={420} y={850} width={700} height={22} fill="#8A5A3C" />
        <rect x={440} y={872} width={18} height={113} fill="#6B4630" />
        <rect x={1082} y={872} width={18} height={113} fill="#6B4630" />
        {/* lamp */}
        <path d="M 1030 850 L 1030 760 L 980 700" stroke={P.cream} strokeWidth={7} fill="none" />
        <path d="M 945 690 L 1010 680 L 995 730 Z" fill={P.lamp} />
        {/* the computer: a wooden case and a small CRT */}
        <rect x={690} y={800} width={190} height={50} fill="#9C6B45" />
        <rect x={706} y={812} width={158} height={10} fill="#3B2A1E" />
        <rect x={720} y={690} width={140} height={112} rx={10} fill="#2A2E33" />
        <rect x={734} y={702} width={112} height={84} rx={6} fill="#061A12" />
        <ellipse cx={790} cy={744} rx={120} ry={90} fill="url(#crt)" />
        {lines.map((ln, i) => {
          const shown = Math.max(0, Math.min(ln.length, typed - i * 6));
          return shown > 0 ? (
            <text key={i} x={740} y={716 + i * 12} fontFamily="JetBrains Mono, monospace" fontSize={10} fill={P.green}>
              {ln.slice(0, shown)}
            </text>
          ) : null;
        })}
        {Math.floor(t * 2) % 2 === 0 && <rect x={740} y={716 + Math.min(5, Math.floor(typed / 6)) * 12} width={6} height={9} fill={P.green} />}
        {/* circuit board + soldering smoke */}
        <rect x={540} y={828} width={110} height={22} fill={P.green} opacity={0.75} />
        {Array.from({ length: 3 }).map((_, i) => {
          const k = ((t * 0.6 + i / 3) % 1);
          return <circle key={i} cx={600 + Math.sin((k + i) * 6) * 12} cy={820 - k * 90} r={6 + k * 14} fill={P.cream} opacity={0.18 * (1 - k)} />;
        })}
        {/* two founders, from behind */}
        <Figure x={590} y={985} s={0.95} shirt="#2F6E8E" hair="#3A2618" arm={6 * Math.sin(t * 3)} />
        <Figure x={900} y={985} s={1.02} shirt="#7A4E3A" hair="#1E1510" arm={-4 + 10 * Math.abs(Math.sin(t * 5.5))} flip />
        {/* garage door rolling up */}
        <rect x={330} y={590} width={860} height={395 * (1 - door * 0.9)} fill="#21507A" />
        {Array.from({ length: 6 }).map((_, i) => (
          <rect key={i} x={330} y={590 + i * 66 * (1 - door * 0.9)} width={860} height={4} fill={P.ink} opacity={0.35} />
        ))}
        {/* driveway */}
        <path d="M 330 985 L 1190 985 L 1400 1080 L 120 1080 Z" fill="#0F2238" />
        <path d="M 330 985 L 1190 985 L 1400 1080 L 120 1080 Z" fill="url(#lampLight)" opacity={0.35} />
      </svg>
      {/* film grain-ish vignette */}
      <AbsoluteFill style={{ background: "radial-gradient(80% 80% at 55% 55%, rgba(0,0,0,0) 55%, rgba(0,0,0,0.55) 100%)" }} />
    </AbsoluteFill>
  );
};

/* ---------------------------------------------------------------- shared bits */

const useT = () => {
  const f = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  return { f, t: f / fps, fps, k: f / Math.max(1, durationInFrames) };
};

/** Every scene sits in the same frame: slow push-in, vignette. */
const Stage: React.FC<{ bg: string; origin?: string; children: React.ReactNode }> = ({ bg, origin = "50% 55%", children }) => {
  const { k } = useT();
  return (
    <AbsoluteFill style={{ background: bg, overflow: "hidden" }}>
      <svg viewBox="0 0 1920 1080" width="100%" height="100%" style={{ transform: `scale(${1.04 + 0.12 * k})`, transformOrigin: origin }}>
        {children}
      </svg>
      <AbsoluteFill style={{ background: "radial-gradient(80% 80% at 50% 55%, rgba(0,0,0,0) 55%, rgba(0,0,0,0.55) 100%)" }} />
    </AbsoluteFill>
  );
};

/** A plain standing figure, front-on but faceless (a head shape, no features). */
const Person: React.FC<{ x: number; y: number; s?: number; c: string; hair?: string; armUp?: number }> = ({ x, y, s = 1, c, hair = "#1E1510", armUp = 0 }) => (
  <g transform={`translate(${x} ${y}) scale(${s})`}>
    <path d="M -55 0 Q -60 -130 0 -140 Q 60 -130 55 0 Z" fill={c} />
    <g transform={`rotate(${-armUp} -45 -110)`}><rect x={-62} y={-115} width={24} height={95} rx={12} fill={c} /></g>
    <g transform={`rotate(${armUp} 45 -110)`}><rect x={38} y={-115} width={24} height={95} rx={12} fill={c} /></g>
    <ellipse cx={0} cy={-178} rx={34} ry={40} fill={P.skin} />
    <path d="M -36 -182 Q -34 -226 0 -224 Q 36 -226 36 -182 Q 20 -204 0 -204 Q -20 -204 -36 -182 Z" fill={hair} />
  </g>
);

/* ---------------------------------------------------------------- scenes */

/** 1972: a small office on Sand Hill Road, golden hills through the window, the founder looking out. */
export const Office1972: React.FC = () => {
  const { t } = useT();
  const fan = (t * 240) % 360;
  return (
    <Stage bg="#2A1F14" origin="45% 50%">
      <rect width={1920} height={1080} fill="#3A2C1E" />
      {/* window */}
      <rect x={300} y={150} width={1000} height={560} fill="#F2C46B" />
      <path d="M 300 520 Q 520 430 760 500 T 1300 470 L 1300 710 L 300 710 Z" fill="#D49A4A" />
      <path d="M 300 600 Q 600 540 900 600 T 1300 590 L 1300 710 L 300 710 Z" fill="#B87A36" />
      {[380, 470, 1150, 1230].map((x, i) => (
        <g key={i} transform={`translate(${x} ${520 + (i % 2) * 30})`}>
          <rect x={-5} y={0} width={10} height={70} fill="#5B4024" />
          <circle cx={0} cy={-10} r={36 + (i % 2) * 8} fill="#7A6A2E" />
        </g>
      ))}
      <circle cx={1120 - 30 * Math.min(1, t / 8)} cy={260 + 20 * Math.min(1, t / 8)} r={60} fill="#FFE2A0" opacity={0.85} />
      <rect x={300} y={150} width={1000} height={560} fill="none" stroke="#5B4024" strokeWidth={26} />
      <rect x={787} y={150} width={26} height={560} fill="#5B4024" />
      {/* light falling on the floor */}
      <path d="M 300 710 L 1300 710 L 1500 1080 L 200 1080 Z" fill="#F2C46B" opacity={0.18} />
      {/* desk */}
      <rect x={1150} y={760} width={620} height={40} fill="#6B4630" />
      <rect x={1180} y={800} width={560} height={200} fill="#5A3A28" />
      <rect x={1260} y={712} width={150} height={48} fill={P.cream} opacity={0.85} />
      <rect x={1440} y={700} width={90} height={60} rx={10} fill="#1E1E1E" />
      <circle cx={1485} cy={724} r={16} fill="#3A3A3A" />
      {/* ceiling fan */}
      <g transform="translate(960 40)">
        <rect x={-4} y={0} width={8} height={40} fill="#1E140C" />
        <ellipse cx={0} cy={48} rx={150 * Math.abs(Math.cos((fan * Math.PI) / 180)) + 20} ry={10} fill="#1E140C" opacity={0.8} />
        <ellipse cx={0} cy={48} rx={150 * Math.abs(Math.sin((fan * Math.PI) / 180)) + 20} ry={10} fill="#1E140C" opacity={0.8} />
      </g>
      {/* the founder at the window, from behind, in a suit */}
      <g transform={`translate(${700} 1000)`}>
        <path d="M -90 80 Q -110 -170 0 -200 Q 110 -170 90 80 Z" fill="#20252E" />
        <rect x={-16} y={-226} width={32} height={30} fill={P.skin} />
        <ellipse cx={0} cy={-262} rx={46} ry={52} fill="#8A8F96" />
        <ellipse cx={-46} cy={-256} rx={9} ry={14} fill={P.skin} />
        <ellipse cx={46} cy={-256} rx={9} ry={14} fill={P.skin} />
      </g>
    </Stage>
  );
};

/** 1999: a server room, racks blinking, two engineers. */
export const ServerRoom: React.FC = () => {
  const { t, k } = useT();
  return (
    <Stage bg="#06131F" origin="50% 50%">
      <rect width={1920} height={1080} fill="#071827" />
      <path d="M 0 820 L 1920 820 L 1920 1080 L 0 1080 Z" fill="#0B2236" />
      {Array.from({ length: 12 }).map((_, i) => (
        <rect key={i} x={0} y={840 + i * 20} width={1920} height={2} fill={P.teal} opacity={0.2} />
      ))}
      <g transform={`translate(${-80 * k} 0)`}>
        {Array.from({ length: 8 }).map((_, r) => {
          const x = 60 + r * 250;
          return (
            <g key={r}>
              <rect x={x} y={180} width={200} height={640} fill="#0F2C44" stroke="#1E4A6A" strokeWidth={4} />
              {Array.from({ length: 16 }).map((__, u) => (
                <g key={u}>
                  <rect x={x + 14} y={196 + u * 38} width={172} height={30} fill="#0A1F33" />
                  {Array.from({ length: 5 }).map((___, l) => {
                    const on = Math.sin(t * (3 + ((r * 7 + u * 3 + l) % 5)) + r + u * 1.7 + l) > 0.2;
                    const col = (r + u + l) % 9 === 0 ? P.lamp : P.green;
                    return <circle key={l} cx={x + 30 + l * 14} cy={211 + u * 38} r={4} fill={col} opacity={on ? 1 : 0.15} />;
                  })}
                  <rect x={x + 110} y={204 + u * 38} width={66} height={14} fill="#123552" />
                </g>
              ))}
            </g>
          );
        })}
        {/* cables overhead */}
        {Array.from({ length: 6 }).map((_, i) => (
          <path key={i} d={`M 0 ${130 + i * 8} Q 960 ${200 + i * 10} 1920 ${120 + i * 9}`} stroke={["#3DDC97", "#FFC24B", "#7FB2FF"][i % 3]} strokeWidth={6} fill="none" opacity={0.55} />
        ))}
      </g>
      <Person x={760} y={1000} s={1.25} c="#2F6E8E" hair="#3A2618" armUp={20 + 10 * Math.sin(t * 2)} />
      <Person x={1160} y={1010} s={1.3} c="#5C6B7A" hair="#141414" />
      <rect x={1330} y={760} width={150} height={100} rx={8} fill="#1B1B1B" />
      <rect x={1342} y={772} width={126} height={74} fill="#06210F" />
      <rect x={1350} y={782} width={(80 + 30 * Math.sin(t * 4)) | 0} height={8} fill={P.green} />
      <rect x={1350} y={800} width={60} height={8} fill={P.green} opacity={0.7} />
    </Stage>
  );
};

/** 2001: an empty grocery warehouse after the crash; the lights go out row by row. */
export const CrashWarehouse: React.FC = () => {
  const { t } = useT();
  const lit = (i: number) => (t < 1.5 + i * 0.9 ? 1 : Math.max(0, 1 - (t - 1.5 - i * 0.9) * 3));
  return (
    <Stage bg="#070D16" origin="50% 60%">
      <rect width={1920} height={1080} fill="#0B1522" />
      <path d="M 0 700 L 1920 700 L 1920 1080 L 0 1080 Z" fill="#101D2D" />
      {[0, 1, 2, 3, 4].map((i) => (
        <g key={i} opacity={0.25 + 0.75 * lit(i)}>
          <rect x={180 + i * 340} y={110} width={220} height={16} fill={P.cream} />
          <path d={`M ${180 + i * 340} 126 L ${400 + i * 340} 126 L ${520 + i * 340} 700 L ${60 + i * 340} 700 Z`} fill={P.cream} opacity={0.07 * lit(i)} />
        </g>
      ))}
      {/* shelving with a few crates left */}
      {[0, 1, 2].map((r) => (
        <g key={r}>
          {[0, 1, 2, 3].map((lvl) => (
            <rect key={lvl} x={150 + r * 600} y={360 + lvl * 110} width={480} height={12} fill="#2A3B52" />
          ))}
          <rect x={150 + r * 600} y={350} width={12} height={360} fill="#2A3B52" />
          <rect x={618 + r * 600} y={350} width={12} height={360} fill="#2A3B52" />
          {[0, 1, 2].map((c) => ((r + c) % 2 === 0 ? <rect key={c} x={190 + r * 600 + c * 140} y={300 + ((r + c) % 3) * 110} width={90} height={60} fill="#6B4E2E" /> : null))}
        </g>
      ))}
      {/* a delivery van, parked, and a CLOSED sign */}
      <g transform="translate(1340 890)">
        <rect x={0} y={-150} width={360} height={150} rx={14} fill="#2F7A55" opacity={0.75} />
        <rect x={260} y={-120} width={80} height={60} fill="#0B1522" />
        <circle cx={70} cy={0} r={34} fill="#05090F" />
        <circle cx={290} cy={0} r={34} fill="#05090F" />
      </g>
      <g transform={`translate(260 830) rotate(${-4 + 2 * Math.sin(t * 1.5)})`}>
        <rect x={0} y={0} width={300} height={110} fill={P.cream} />
        <text x={150} y={74} textAnchor="middle" fontFamily="JetBrains Mono, monospace" fontWeight={800} fontSize={58} fill="#111">CLOSED</text>
      </g>
    </Stage>
  );
};

/** October 2008: a boardroom watching one slide. */
export const Boardroom2008: React.FC<{ slide?: string }> = ({ slide = "R.I.P. GOOD TIMES" }) => {
  const { t } = useT();
  const drop = Math.min(1, t / 4);
  return (
    <Stage bg="#060B12" origin="50% 40%">
      <rect width={1920} height={1080} fill="#0A1220" />
      {/* projector beam + screen */}
      <path d="M 960 1080 L 520 120 L 1400 120 Z" fill={P.cream} opacity={0.05} />
      <rect x={520} y={110} width={880} height={470} fill="#EDEAE2" />
      <text x={960} y={250} textAnchor="middle" fontFamily="Inter, sans-serif" fontWeight={900} fontSize={70} fill="#111">{slide}</text>
      <polyline
        points={Array.from({ length: 12 }).map((_, i) => `${600 + i * 66},${300 + (i < 5 ? i * 6 : 30 + (i - 5) * 30 * drop)}`).join(" ")}
        fill="none" stroke="#B23B3B" strokeWidth={8} />
      {/* table */}
      <path d="M 300 1080 L 760 700 L 1160 700 L 1620 1080 Z" fill="#3B2A1E" />
      <path d="M 330 1080 L 770 712 L 1150 712 L 1590 1080 Z" fill="#4A3526" />
      {/* executives along both sides, heads turned to the screen */}
      {[0, 1, 2, 3, 4].map((i) => (
        <g key={i}>
          <g transform={`translate(${700 - i * 95} ${760 + i * 70}) scale(${0.7 + i * 0.12})`}>
            <path d="M -70 60 Q -80 -100 0 -120 Q 80 -100 70 60 Z" fill="#1B2330" />
            <ellipse cx={0} cy={-150} rx={36} ry={42} fill={["#1E1510", "#3A2618", "#8A8F96", "#141414", "#5A4030"][i]} />
          </g>
          <g transform={`translate(${1220 + i * 95} ${760 + i * 70}) scale(${0.7 + i * 0.12})`}>
            <path d="M -70 60 Q -80 -100 0 -120 Q 80 -100 70 60 Z" fill="#1B2330" />
            <ellipse cx={0} cy={-150} rx={36} ry={42} fill={["#141414", "#8A8F96", "#3A2618", "#1E1510", "#5A4030"][i]} />
          </g>
        </g>
      ))}
    </Stage>
  );
};

/** IPO day: a bell, confetti, a crowd with arms up, a ticker running. */
export const IpoBell: React.FC<{ ticker?: string }> = ({ ticker = "GOOG  +18%   ·   IPO DAY   ·   " }) => {
  const { t, f } = useT();
  const swing = 12 * Math.sin(t * 6) * Math.max(0, 1 - t / 5);
  return (
    <Stage bg="#071426" origin="50% 40%">
      <rect width={1920} height={1080} fill="#0B1E36" />
      <rect x={0} y={640} width={1920} height={440} fill="#0F2740" />
      {/* balcony + bell */}
      <rect x={560} y={330} width={800} height={60} fill="#1F4A73" />
      <g transform={`translate(960 140) rotate(${swing})`}>
        <rect x={-6} y={0} width={12} height={60} fill="#C99A2E" />
        <path d="M -90 170 Q -80 60 0 56 Q 80 60 90 170 Z" fill="#E2B23F" />
        <circle cx={0} cy={182} r={16} fill="#C99A2E" />
      </g>
      {/* confetti */}
      {Array.from({ length: 70 }).map((_, i) => {
        const x = (i * 211) % 1920;
        const y = ((i * 97 + f * (3 + (i % 4))) % 1200) - 100;
        const col = [P.green, P.lamp, P.cream, "#7FB2FF"][i % 4];
        return <rect key={i} x={x + 20 * Math.sin(t * 2 + i)} y={y} width={14} height={8} fill={col} transform={`rotate(${(f * 7 + i * 40) % 360} ${x} ${y})`} />;
      })}
      {/* crowd */}
      {Array.from({ length: 11 }).map((_, i) => (
        <Person key={i} x={120 + i * 170} y={1040 + (i % 2) * 30} s={1.05 + (i % 3) * 0.08} c={["#2F6E8E", "#5C6B7A", "#7A4E3A", "#2F7A55"][i % 4]} hair={["#1E1510", "#3A2618", "#8A8F96"][i % 3]} armUp={i % 2 ? 150 + 10 * Math.sin(t * 4 + i) : 30} />
      ))}
      {/* ticker */}
      <rect x={0} y={560} width={1920} height={70} fill="#050B14" />
      <text x={1920 - ((f * 6) % 2400)} y={608} fontFamily="JetBrains Mono, monospace" fontWeight={800} fontSize={40} fill={P.green}>
        {ticker.repeat(6)}
      </text>
    </Stage>
  );
};

/** Venture math: one fund (left) sends money to many startups; most fade, one grows huge. */
export const MoneyFlow: React.FC = () => {
  const { t } = useT();
  const targets = [[1200, 250], [1450, 380], [1250, 560], [1550, 640], [1300, 850]];
  return (
    <Stage bg="#071426" origin="50% 50%">
      <rect width={1920} height={1080} fill="#0B1E36" />
      {/* fund building */}
      <g transform="translate(330 820)">
        <rect x={-150} y={-380} width={300} height={380} fill="#1F4A73" />
        <path d="M -180 -380 L 0 -470 L 180 -380 Z" fill="#2A5A86" />
        {[0, 1, 2, 3].map((c) => <rect key={c} x={-120 + c * 66} y={-330} width={36} height={300} fill="#173A5C" />)}
      </g>
      {targets.map(([x, y], i) => {
        const winner = i === 2;
        const grow = winner ? 1 + 2.2 * Math.max(0, Math.min(1, (t - 3) / 2.5)) : Math.max(0.15, 1 - Math.max(0, t - 3.5 - i * 0.3) * 0.5);
        return (
          <g key={i}>
            <path d={`M 480 560 Q ${(480 + x) / 2} ${y - 120} ${x} ${y}`} stroke={P.green} strokeOpacity={0.25} strokeWidth={4} fill="none" strokeDasharray="10 12" />
            {[0, 1, 2].map((d) => {
              const p = ((t * 0.5 + d / 3 + i * 0.13) % 1);
              const bx = (1 - p) * (1 - p) * 480 + 2 * (1 - p) * p * ((480 + x) / 2) + p * p * x;
              const by = (1 - p) * (1 - p) * 560 + 2 * (1 - p) * p * (y - 120) + p * p * y;
              return t < 3.5 ? <circle key={d} cx={bx} cy={by} r={12} fill={P.green} /> : null;
            })}
            <g transform={`translate(${x} ${y}) scale(${grow})`} opacity={winner ? 1 : Math.min(1, grow + 0.2)}>
              <rect x={-50} y={-60} width={100} height={60} fill={winner ? P.green : "#2A5A86"} />
              <rect x={-38} y={-48} width={22} height={18} fill="#0B1E36" opacity={0.4} />
              <rect x={10} y={-48} width={22} height={18} fill="#0B1E36" opacity={0.4} />
            </g>
          </g>
        );
      })}
    </Stage>
  );
};

/** One disc splits into three that drift apart (Sequoia, 2023). */
export const SplitThree: React.FC<{ labels?: string[] }> = ({ labels = ["HONGSHAN", "SEQUOIA", "PEAK XV"] }) => {
  const { t } = useT();
  const sp = Math.max(0, Math.min(1, (t - 1.2) / 2.2));
  const e = sp * sp * (3 - 2 * sp);
  const pieces = [-1, 0, 1];
  return (
    <Stage bg="#060B12" origin="50% 50%">
      <rect width={1920} height={1080} fill="#081322" />
      <defs>
        <clipPath id="disc"><circle cx={960} cy={500} r={300} /></clipPath>
      </defs>
      {pieces.map((d, i) => (
        <g key={i} transform={`translate(${d * 520 * e} ${Math.abs(d) * 60 * e})`}>
          <g clipPath="url(#disc)">
            <rect x={660 + i * 200} y={200} width={200} height={600} fill={i === 1 ? P.green : "#2A5A86"} />
            {[0, 1, 2, 3, 4].map((b) => <rect key={b} x={660 + i * 200} y={200 + b * 120 + 56} width={200} height={8} fill="#081322" />)}
          </g>
          <text x={760 + i * 200} y={900} textAnchor="middle" fontFamily="JetBrains Mono, monospace" fontWeight={800} fontSize={40} fill={P.cream} opacity={e}>{labels[i]}</text>
        </g>
      ))}
    </Stage>
  );
};

export const ILLOS: Record<string, React.FC<Record<string, unknown>>> = {
  garage: Garage as React.FC<Record<string, unknown>>,
  office1972: Office1972 as React.FC<Record<string, unknown>>,
  serverRoom: ServerRoom as React.FC<Record<string, unknown>>,
  crash: CrashWarehouse as React.FC<Record<string, unknown>>,
  boardroom: Boardroom2008 as React.FC<Record<string, unknown>>,
  ipo: IpoBell as React.FC<Record<string, unknown>>,
  money: MoneyFlow as React.FC<Record<string, unknown>>,
  split: SplitThree as React.FC<Record<string, unknown>>,
};
