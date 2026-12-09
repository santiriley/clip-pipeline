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
