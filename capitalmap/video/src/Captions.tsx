import React from "react";
import { useCurrentFrame } from "remotion";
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

/** Word-by-word captions in chunks of up to 4 words, current word in brand green. */
export const Captions: React.FC<{ words: Word[] }> = ({ words }) => {
  const t = useCurrentFrame() / FPS;
  const idx = words.findIndex((w) => t >= w.start && t < w.end);
  const cur = idx === -1 ? (t < (words[0]?.start ?? 0) ? -1 : words.length - 1) : idx;
  if (cur < 0) return null;
  const group = chunks(words).find((g) => g.includes(cur)) ?? [cur];
  const start = group[0];
  const chunk = group.map((i) => words[i]);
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
      }}
    >
      {chunk.map((w, i) => {
        const active = start + i === cur;
        return (
          <span
            key={start + i}
            style={{
              color: active ? C.money : C.text,
              transform: active ? "scale(1.06)" : "none",
              textShadow: "0 6px 0 rgba(0,0,0,0.55), 0 0 24px rgba(0,0,0,0.6)",
            }}
          >
            {w.text}
          </span>
        );
      })}
    </div>
  );
};
