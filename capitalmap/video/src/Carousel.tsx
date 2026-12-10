import React from "react";
import { AbsoluteFill, Img, staticFile, useCurrentFrame } from "remotion";
import { Globe } from "./Globe";
import { fitCamera } from "./geo";
import { displayDate } from "./dates";
import { C, FONT, MONO, SERIF } from "./theme";
import { Episode } from "./types";

/** Instagram/Facebook/X carousel for one deal, 1080x1350: one slide per frame (render with --sequence). */
export const SLIDES = 4;

const BG = "radial-gradient(120% 80% at 50% 30%, #0A1424 0%, #03060B 70%)";
const Brand: React.FC<{ n: number }> = ({ n }) => (
  <div style={{ position: "absolute", left: 64, right: 64, bottom: 48, display: "flex", justifyContent: "space-between", fontFamily: MONO, fontWeight: 800, fontSize: 24, letterSpacing: 4 }}>
    <span style={{ color: C.money }}>CAPITAL MAP</span>
    <span style={{ color: C.muted }}>{n + 1} / {SLIDES}{n < SLIDES - 1 ? "  ·  SWIPE" : ""}</span>
  </div>
);

const Map: React.FC<{ ep: Episode; cy: number; scale?: number; dim?: number }> = ({ ep, cy, scale = 1, dim = 0 }) => {
  const fit = fitCamera([ep.company.city, ...ep.investors.map((i) => i.city)]);
  return (
    <Globe center={fit.center} R={fit.R * scale} cy={cy} company={ep.company} investors={ep.investors}
      arcs={ep.investors.map(() => 1)} labels={1} pulse={0} dim={dim} layoutCam={{ center: fit.center, R: fit.R * scale, cy }} />
  );
};

const Cover: React.FC<{ ep: Episode }> = ({ ep }) => (
  <>
    <Map ep={ep} cy={560} scale={0.9} dim={0.45} />
    <div style={{ position: "absolute", left: 64, right: 64, top: 70, fontFamily: FONT, color: C.text }}>
      <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 30, letterSpacing: 4, color: C.money }}>{ep.kicker}</div>
      <div style={{ marginTop: 18, fontWeight: 900, fontSize: ep.headline.length > 28 ? 92 : 112, lineHeight: 0.98, letterSpacing: -3, textTransform: "uppercase", textShadow: "0 6px 30px rgba(0,0,0,0.7)" }}>
        {ep.headline}
      </div>
    </div>
    <div style={{ position: "absolute", left: 64, right: 64, bottom: 130, fontFamily: FONT, color: C.text }}>
      <div style={{ fontWeight: 900, fontSize: 170, lineHeight: 1, color: C.money, letterSpacing: -6 }}>{ep.deal.amount}</div>
      <div style={{ marginTop: 6, fontWeight: 800, fontSize: 48 }}>{ep.company.name} · {ep.deal.round}</div>
    </div>
  </>
);

const News: React.FC<{ ep: Episode }> = ({ ep }) => {
  const src = ep.source;
  return (
    <>
      <Map ep={ep} cy={330} scale={0.6} />
      <div style={{ position: "absolute", left: 64, right: 64, top: 560, fontFamily: FONT }}>
        <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 28, letterSpacing: 4, color: C.money }}>THE NEWS</div>
        <div style={{ marginTop: 18, background: "#FFFFFF", borderRadius: 14, overflow: "hidden", boxShadow: "0 24px 60px rgba(0,0,0,0.6)" }}>
          <div style={{ background: "#0A0A0A", padding: "16px 24px", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <span style={{ display: "flex", alignItems: "center", gap: 14, color: "#FFF", fontWeight: 800, fontSize: 30 }}>
              {src.logo && <Img src={staticFile(src.logo)} style={{ width: 40, height: 40, borderRadius: 20, background: "#FFF" }} />}
              {src.name.replace(/ \(.*\)$/, "").toUpperCase()}
            </span>
            <span style={{ fontFamily: MONO, color: "#BBB", fontSize: 24 }}>{displayDate(src.published || ep.date)}</span>
          </div>
          <div style={{ padding: "26px 28px 22px", fontFamily: SERIF, fontSize: 50, lineHeight: 1.18, color: "#111" }}>{src.title || ep.headline}</div>
          <div style={{ padding: "0 28px 20px", fontFamily: MONO, fontSize: 20, color: "#888" }}>Headline as published</div>
        </div>
        {src.image && <Img src={staticFile(src.image)} style={{ marginTop: 22, width: "100%", height: 300, objectFit: "cover", borderRadius: 14 }} />}
      </div>
    </>
  );
};

const Sheet: React.FC<{ ep: Episode }> = ({ ep }) => {
  const others = ep.investors.filter((i) => !i.lead).map((i) => i.name);
  const rows: [string, string, string][] = [
    ["ROUND", ep.deal.round + (ep.deal.valuation ? ` at ${ep.deal.valuation}` : ""), C.money],
    ["LED BY", ep.investors.filter((i) => i.lead).map((i) => i.name).join(" + ") || "Undisclosed", C.lead],
    ...(others.length ? ([["ALSO IN", others.slice(0, 3).join(", "), C.other]] as [string, string, string][]) : []),
    ["WHAT THEY DO", ep.company.what, C.text],
    ["BASED IN", ep.company.city.name, C.muted],
  ];
  return (
    <>
      <Map ep={ep} cy={300} scale={0.55} />
      <div style={{ position: "absolute", left: 64, right: 64, top: 560, fontFamily: FONT, color: C.text, display: "flex", flexDirection: "column", gap: 26 }}>
        {rows.map(([k, v, col]) => (
          <div key={k} style={{ borderLeft: `6px solid ${col}`, paddingLeft: 24 }}>
            <div style={{ fontFamily: MONO, fontSize: 26, color: C.muted, letterSpacing: 3 }}>{k}</div>
            <div style={{ fontWeight: 800, fontSize: v.length > 34 ? 42 : 54, lineHeight: 1.1 }}>{v}</div>
          </div>
        ))}
      </div>
    </>
  );
};

const Take: React.FC<{ ep: Episode }> = ({ ep }) => {
  const last = ep.scenes.find((s) => s.kind === "take")?.narration ?? "";
  const q = (last.match(/[^.!?]*\?/g) ?? []).pop()?.trim();
  return (
    <div style={{ position: "absolute", left: 64, right: 64, top: 150, fontFamily: FONT, color: C.text }}>
      <div style={{ fontFamily: MONO, fontWeight: 800, fontSize: 30, letterSpacing: 4, color: C.money }}>THE TAKE</div>
      <div style={{ marginTop: 24, fontWeight: 900, fontSize: 82, lineHeight: 1.06, letterSpacing: -1 }}>{ep.take}</div>
      {q && <div style={{ marginTop: 56, fontWeight: 800, fontSize: 48, lineHeight: 1.15, color: C.lead }}>{q}</div>}
      <div style={{ marginTop: 70, fontWeight: 700, fontSize: 36, color: C.muted }}>Follow @capitalmapdaily: two deals a day, mapped.</div>
    </div>
  );
};

export const Carousel: React.FC<Episode> = (ep) => {
  const n = Math.min(useCurrentFrame(), SLIDES - 1);
  return (
    <AbsoluteFill style={{ background: BG, overflow: "hidden" }}>
      {n === 0 && <Cover ep={ep} />}
      {n === 1 && <News ep={ep} />}
      {n === 2 && <Sheet ep={ep} />}
      {n === 3 && <Take ep={ep} />}
      <Brand n={n} />
    </AbsoluteFill>
  );
};
