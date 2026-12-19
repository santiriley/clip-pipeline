import React, { createContext, useContext } from "react";
import { C } from "./theme";

/**
 * The video's look. "classic" is today's style (satellite globe, beige paper page). "pastel" is the flat vector style
 * Santi picked from the explainer-video kit test (Dec 18): a dark green field, flat land, cream cards with navy ink,
 * clay, gold and teal accents. Every scene reads its colours from here, so one prop switches the whole video.
 */
export type LookName = "classic" | "pastel";

export type Look = {
  name: LookName;
  // The map
  satellite: boolean;
  water: string;
  land: string;
  border: string;
  borderOpacity: number;
  /** Fill of the company's country and of the investors' countries on a flat map. */
  companyLand: string;
  leadLand: string;
  otherLand: string;
  /** Outline of the story's countries. */
  landEdge: string;
  flags: boolean;
  money: string;
  lead: string;
  other: string;
  key: string;
  /** Caption pill and the ink on it. */
  hi: string;
  hiInk: string;
  arcLead: string;
  arcOther: string;
  pinBody: string;
  pinEdge: string;
  /** The company's pin core and its pulse ring. */
  pulse: string;
  /** Place line on a tag (null: the tag's accent colour). */
  tagSub: string | null;
  tagBg: string;
  tagInk: string;
  tagEdge: string;
  stamp: string;
  countBg: string;
  countInk: string;
  dim: string;
  text: string;
  muted: string;
  /** Text on a money-coloured chip, and the white boxes of the hook line. */
  chipInk: string;
  boxBg: string;
  /** Dark panels: the full-screen visual behind the chart and the take card. */
  panel: string;
  shade: string;
  // The paper page (deal scene)
  darkPage: boolean;
  page: React.CSSProperties;
  ink: string;
  faded: string;
  rule: string;
  cardBg: string;
  cardHi: string;
  cardInk: string;
  cardBorder: string;
  cardShadow: string;
  pageGreen: string;
  fillGreen: string;
  red: string;
  tape: string;
};

export const CLASSIC: Look = {
  name: "classic",
  satellite: true,
  water: "#0D3A66",
  land: "#2A3D52",
  border: "#FFFFFF",
  borderOpacity: 0.35,
  companyLand: C.money,
  leadLand: C.lead,
  otherLand: C.other,
  landEdge: "#FFFFFF",
  flags: true,
  money: C.money,
  lead: C.lead,
  other: C.other,
  key: C.key,
  hi: C.hi,
  hiInk: "#08301F",
  arcLead: C.lead,
  arcOther: C.other,
  pinBody: "#FFFFFF",
  pinEdge: "#0A0A0A",
  pulse: C.money,
  tagSub: null,
  tagBg: "#07090D",
  tagInk: "#FFFFFF",
  tagEdge: "rgba(255,255,255,0.18)",
  stamp: "#E23B2F",
  countBg: "#FFFFFF",
  countInk: "#111111",
  dim: "#04070C",
  text: C.text,
  muted: C.muted,
  chipInk: "#05080D",
  boxBg: "#FFFFFF",
  panel: "#05070B",
  shade: "#000000",
  darkPage: false,
  page: {
    background: "#F2EFE7",
    backgroundImage:
      "radial-gradient(ellipse 85% 70% at 50% 45%, rgba(0,0,0,0) 55%, rgba(60,50,30,0.16) 100%), linear-gradient(rgba(30,50,90,0.06) 1px, transparent 1px), linear-gradient(90deg, rgba(30,50,90,0.06) 1px, transparent 1px)",
    backgroundSize: "100% 100%, 72px 72px, 72px 72px",
  },
  ink: "#121212",
  faded: "#6E6A62",
  rule: "rgba(18,18,18,0.35)",
  cardBg: "#FFFFFF",
  cardHi: "#E7F7EF",
  cardInk: "#121212",
  cardBorder: "4px solid #121212",
  cardShadow: "8px 8px 0 #121212",
  pageGreen: "#0E9F63",
  fillGreen: "#0E9F63",
  red: "#C8102E",
  tape: "rgba(230,214,160,0.85)",
};

// Colours as rendered in the kit test's pastel vector scene (explainer-kit-test/scenes/capmap/pastel-vector).
const P = {
  field: "#191F18",
  deep: "#121711",
  water: "#141A13",
  land: "#2C3B2C",
  border: "#0E140D",
  cream: "#F9F4E8",
  paper: "#F0F7EF",
  sub: "#B9C7B4",
  navy: "#192D49",
  navySub: "#4C5D6E",
  clay: "#D56242",
  green: "#64C66A",
  gold: "#FFCB49",
  teal: "#64AEA5",
  shadow: "#0C110B",
};

export const PASTEL: Look = {
  name: "pastel",
  satellite: false,
  water: P.water,
  land: P.land,
  border: P.border,
  borderOpacity: 1,
  companyLand: P.teal,
  leadLand: P.gold,
  otherLand: "#8FB7C9",
  landEdge: P.cream,
  flags: false,
  money: P.green,
  lead: P.gold,
  other: P.teal,
  key: P.green,
  hi: P.gold,
  hiInk: P.navy,
  arcLead: P.cream,
  arcOther: P.sub,
  pinBody: P.cream,
  pinEdge: P.shadow,
  pulse: P.clay,
  tagSub: P.navySub,
  tagBg: P.cream,
  tagInk: P.navy,
  tagEdge: "rgba(12,17,11,0.5)",
  stamp: P.clay,
  countBg: P.cream,
  countInk: P.navy,
  dim: P.deep,
  text: P.paper,
  muted: P.sub,
  chipInk: P.navy,
  boxBg: P.cream,
  panel: P.field,
  shade: P.shadow,
  darkPage: true,
  page: {
    background: P.field,
    backgroundImage:
      "radial-gradient(ellipse 80% 62% at 50% 40%, #22301F 0%, rgba(25,31,24,0) 70%), repeating-radial-gradient(circle at 18% 112%, rgba(240,247,239,0) 0 58px, rgba(240,247,239,0.045) 58px 60px)",
    backgroundSize: "100% 100%, 100% 100%",
  },
  ink: P.paper,
  faded: P.sub,
  rule: "rgba(240,247,239,0.28)",
  cardBg: P.cream,
  cardHi: "#E4F3DC",
  cardInk: P.navy,
  cardBorder: "0px solid transparent",
  cardShadow: `12px 12px 0 ${P.shadow}`,
  pageGreen: P.green,
  fillGreen: P.green,
  red: P.clay,
  tape: "rgba(255,203,73,0.8)",
};

export const LOOKS: Record<LookName, Look> = { classic: CLASSIC, pastel: PASTEL };

const LookContext = createContext<Look>(CLASSIC);

export const LookProvider: React.FC<{ name?: string; children: React.ReactNode }> = ({ name, children }) => (
  <LookContext.Provider value={LOOKS[(name as LookName)] ?? CLASSIC}>{children}</LookContext.Provider>
);

export const useLook = (): Look => useContext(LookContext);
