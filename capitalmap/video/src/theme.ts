import { loadFont } from "@remotion/fonts";
import { staticFile } from "remotion";

// Fonts ship with the repo (OFL, see public/fonts) so renders never depend on Google Fonts.
loadFont({ family: "Inter", url: staticFile("fonts/inter-latin-wght-normal.woff2"), weight: "100 900" });
loadFont({ family: "Source Serif 4", url: staticFile("fonts/source-serif-4-latin-opsz-normal.woff2"), weight: "200 900" });
loadFont({ family: "JetBrains Mono", url: staticFile("fonts/jetbrains-mono-latin-wght-normal.woff2"), weight: "100 800" });

export const FONT = "Inter, sans-serif";
export const SERIF = "'Source Serif 4', Georgia, serif";
export const MONO = "'JetBrains Mono', monospace";

export const C = {
  bg0: "#0E3A62",
  bg1: "#14507A",
  land: "#2E6B3A",
  landEdge: "#3E8A48",
  ocean: "#1A6EA8",
  grid: "rgba(120,160,210,0.10)",
  text: "#F2F6FB",
  muted: "#8FA6C2",
  money: "#3DDC97", // the brand green: money, the company
  lead: "#FFC24B", // lead investors
  other: "#7FB2FF", // other investors
  key: "#3DDC97", // caption keywords: the brand green, one accent across the whole video
  hi: "#7FEBBB", // headline highlight: a lighter brand green so the black headline text stays readable
};

export const W = 1080;
export const H = 1920;
export const FPS = 30;
