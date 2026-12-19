import React from "react";
import { Easing, interpolate, useCurrentFrame } from "remotion";
import { FONT, FPS } from "./theme";
import { Word } from "./types";
import { useLook } from "./look";

const MAX_WORDS = 4;
const MAX_CHARS = 18;
const FONT_SIZE = 60;
const FADE_FRAMES = 5; // 4-6 frames at 30fps, about a sixth of a second
const CHAR = FONT_SIZE * 0.72;
const GAP = 18;

const clamp = { extrapolateLeft: "clamp" as const, extrapolateRight: "clamp" as const };
const ease = Easing.out(Easing.cubic);

/** Groups that fit on one line and never run across a sentence or clause break. */
const chunks = (words: Word[]): number[][] => {
  const out: number[][] = [];
  let cur: number[] = [];
  let len = 0;
  words.forEach((w, i) => {
    if (cur.length && len + 1 + w.text.length > MAX_CHARS) {
      out.push(cur);
      cur = [];
      len = 0;
    }
    cur.push(i);
    len += (len ? 1 : 0) + w.text.length;
    if (cur.length >= MAX_WORDS || /[.?!,;:]$/.test(w.text)) {
      out.push(cur);
      cur = [];
      len = 0;
    }
  });
  if (cur.length) out.push(cur);
  return out;
};

const norm = (t: string) =>
  t.toLowerCase().replace(/['’]s$/, "").replace(/[^a-z0-9$%.]/g, "").replace(/\.$/, "");

const NUMBER_WORDS = new Set(
  ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen " +
    "eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million billion trillion " +
    "percent half double triple tripled doubled").split(" "),
);

const isKey = (text: string, keys: Set<string>) => {
  const n = norm(text);
  return /[$€£]|\d/.test(text) || keys.has(n) || NUMBER_WORDS.has(n) || n.split("-").some((p) => NUMBER_WORDS.has(p));
};

type Box = { x: number; w: number };

const layout = (group: number[], words: Word[]): { boxes: Box[]; total: number } => {
  const boxes: Box[] = [];
  let x = 0;
  group.forEach((i, n) => {
    const w = Math.max(CHAR, words[i].text.length * CHAR);
    boxes.push({ x, w });
    x += w + (n < group.length - 1 ? GAP : 0);
  });
  return { boxes, total: x };
};

const Line: React.FC<{
  group: number[];
  words: Word[];
  cur: number;
  keys: Set<string>;
  opacity: number;
  slide: boolean;
  paper?: boolean;
}> = ({ group, words, cur, keys, opacity, slide, paper: onPaper }) => {
  const L = useLook();
  // The pastel look's page is dark, so its captions keep the light map colours there.
  const paper = onPaper && !L.darkPage;
  const { boxes, total } = layout(group, words);
  const n = Math.max(0, group.indexOf(cur));
  const t = useCurrentFrame() / FPS;
  const since = Math.max(0, (t - words[group[n]].start) * FPS);
  const u = slide
    ? interpolate(since, [0, FADE_FRAMES], [0, 1], { ...clamp, easing: ease })
    : 1;
  const from = n > 0 ? boxes[n - 1] : boxes[n];
  const to = boxes[n];
  const x = interpolate(u, [0, 1], [from.x, to.x]);
  const width = interpolate(u, [0, 1], [from.w, to.w]);
  const pop = 1 + 0.07 * Math.sin(Math.min(1, u) * Math.PI);
  return (
    <div style={{ position: "absolute", left: 0, right: 0, top: 0, height: FONT_SIZE * 1.45, opacity, display: "flex", justifyContent: "center" }}>
      <div style={{ position: "relative", width: total, height: "100%" }}>
        <div
          style={{
            position: "absolute",
            left: x - 10,
            width: width + 20,
            top: 2,
            height: FONT_SIZE * 1.22,
            background: L.hi,
            borderRadius: 10,
            transform: `scale(${pop})`,
            transformOrigin: "center center",
          }}
        />
        {group.map((i, k) => (
          <span
            key={i}
            style={{
              position: "absolute",
              left: boxes[k].x,
              width: boxes[k].w,
              top: 6,
              textAlign: "center",
              // Karaoke: the spoken word sits in the pill, said key words stay green, words still to come wait dimmed.
              // On the white paper scenes the same words go to dark ink so they stay readable.
              color: i === cur ? L.hiInk : i < cur && isKey(words[i].text, keys) ? (paper ? "#0E9F63" : L.key) : i > cur ? (paper ? "rgba(18,18,18,0.38)" : "rgba(255,255,255,0.5)") : paper ? "#121212" : L.name === "pastel" ? L.text : "#FFFFFF",
              fontFamily: FONT,
              fontWeight: 800,
              fontSize: FONT_SIZE,
              letterSpacing: -0.4,
              textShadow: paper || isKey(words[i].text, keys) ? "none" : "0 2px 8px rgba(0,0,0,0.85)",
              whiteSpace: "nowrap",
            }}
          >
            {words[i].text}
          </span>
        ))}
      </div>
    </div>
  );
};

/**
 * One caption line in the lower middle, under the b-roll card and above the platform buttons.
 * The font size is fixed (60px). Words still to come are dimmed. A single green pill slides onto the spoken word over five frames, with a small scale
 * as it lands. The next chunk fades in over the same five frames.
 */
export const Captions: React.FC<{ words: Word[]; keywords?: string[]; paper?: boolean; hide?: [number, number][]; top?: number }> = ({ words, keywords = [], paper, hide = [], top = 1500 }) => {
  const t = useCurrentFrame() / FPS;
  // While the page sets the line itself in big ink, the caption would only repeat it.
  if (hide.some(([a, b]) => t >= a && t < b)) return null;
  const keys = new Set(keywords.map(norm).filter((k) => k.length > 1));
  let cur = -1;
  for (let i = 0; i < words.length; i++) {
    if (words[i].start <= t) cur = i;
    else break;
  }
  if (cur < 0) return null;
  const groups = chunks(words);
  const gi = Math.max(0, groups.findIndex((g) => g.includes(cur)));
  const group = groups[gi] ?? [cur];
  const prev = gi > 0 ? groups[gi - 1] : null;
  const atStart = group[0] === cur;
  const since = Math.max(0, (t - words[cur].start) * FPS);
  const fade = atStart && prev ? interpolate(since, [0, FADE_FRAMES], [0, 1], { ...clamp, easing: ease }) : 1;
  return (
    <div style={{ position: "absolute", left: 70, right: 220, top, height: FONT_SIZE * 1.5 }}>
      {prev && fade < 1 ? <Line group={prev} words={words} cur={prev[prev.length - 1]} keys={keys} opacity={1 - fade} slide={false} paper={paper} /> : null}
      <Line group={group} words={words} cur={cur} keys={keys} opacity={fade} slide paper={paper} />
    </div>
  );
};
