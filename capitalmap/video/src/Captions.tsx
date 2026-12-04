import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { C, FONT, FPS } from "./theme";
import { Word } from "./types";

const CHUNK = 4;

/** Groups of up to 4 words that never run across a sentence or clause break. */
const chunks = (words: Word[]): number[][] => {
  const out: number[][] = [];
  let cur: number[] = [];
  words.forEach((w, i) => {
    cur.push(i);
    if (cur.length >= CHUNK || /[.?!,;:]$/.test(w.text)) {
      out.push(cur);
      cur = [];
    }
  });
  if (cur.length) out.push(cur);
  return out;
};

/**
 * Captions in steady chunks: a chunk appears once, stays put, and only the colour of the spoken word changes.
 * The current word is the last one whose start has passed, so pauses between words never make the text jump.
 */
export const Captions: React.FC<{ words: Word[] }> = ({ words }) => {
  const t = useCurrentFrame() / FPS;
  let cur = -1;
  for (let i = 0; i < words.length; i++) {
    if (words[i].start <= t) cur = i;
    else break;
  }
  if (cur < 0) return null;
  const group = chunks(words).find((g) => g.includes(cur)) ?? [cur];
  const start = group[0];
  // Gentle fade-up when a new chunk appears; nothing moves after that.
  const since = t - words[start].start;
  const appear = interpolate(since, [0, 0.12], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div
      style={{
        position: "absolute",
        left: 70,
        right: 70,
        top: 1330,
        display: "flex",
        flexWrap: "wrap",
        justifyContent: "center",
        gap: "0 22px",
        fontFamily: FONT,
        fontWeight: 900,
        fontSize: 76,
        lineHeight: 1.15,
        textAlign: "center",
        textTransform: "uppercase",
        letterSpacing: -1,
        opacity: appear,
        transform: `translateY(${(1 - appear) * 12}px)`,
      }}
    >
      {group.map((i) => (
        <span
          key={i}
          style={{
            color: i === cur ? C.money : i < cur ? C.text : "rgba(242,246,251,0.55)",
            textShadow: "0 6px 0 rgba(0,0,0,0.55), 0 0 24px rgba(0,0,0,0.6)",
          }}
        >
          {words[i].text}
        </span>
      ))}
    </div>
  );
};
