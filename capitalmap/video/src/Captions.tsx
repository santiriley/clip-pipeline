import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { C, FONT, FPS, W } from "./theme";
import { Word } from "./types";

const MAX_WORDS = 4;
const MAX_CHARS = 24; // keeps every chunk on one line at the top of the frame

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

// The narration spells numbers out ("three billion"), so number words count as keywords too.
const NUMBER_WORDS = new Set(
  ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen " +
    "eighteen nineteen twenty thirty forty fifty sixty seventy eighty ninety hundred thousand million billion trillion " +
    "percent half double triple tripled doubled").split(" "),
);

/** Money, numbers and the story's names are keywords, coloured red like a news ticker. */
const isKey = (text: string, keys: Set<string>) => {
  const n = norm(text);
  return /[$€£]|\d/.test(text) || keys.has(n) || NUMBER_WORDS.has(n) || n.split("-").some((p) => NUMBER_WORDS.has(p));
};

/**
 * One line of captions at the top of the frame. A line appears once and stays put; words fade in as they are
 * spoken in place (their space is reserved), so nothing shifts. Keywords are red, the rest white.
 */
export const Captions: React.FC<{ words: Word[]; keywords?: string[] }> = ({ words, keywords = [] }) => {
  const t = useCurrentFrame() / FPS;
  const keys = new Set(keywords.map(norm).filter((k) => k.length > 1));
  let cur = -1;
  for (let i = 0; i < words.length; i++) {
    if (words[i].start <= t) cur = i;
    else break;
  }
  if (cur < 0) return null;
  const group = chunks(words).find((g) => g.includes(cur)) ?? [cur];
  const text = group.map((i) => words[i].text).join(" ");
  // Shrink long lines rather than wrap them.
  const fontSize = Math.min(64, ((W - 140) / Math.max(1, text.length)) * 1.75);
  return (
    <div
      style={{
        position: "absolute",
        left: 70,
        right: 70,
        top: 250,
        textAlign: "center",
        whiteSpace: "nowrap",
        fontFamily: FONT,
        fontWeight: 700,
        fontSize,
        letterSpacing: -0.5,
      }}
    >
      {group.map((i, n) => {
        const op = i <= cur ? interpolate(t - words[i].start, [0, 0.08], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 0;
        return (
          <span
            key={i}
            style={{
              opacity: op,
              color: isKey(words[i].text, keys) ? C.key : "#FFFFFF",
              textShadow: "0 3px 10px rgba(0,0,0,0.9), 0 0 2px rgba(0,0,0,0.9)",
            }}
          >
            {words[i].text}
            {n < group.length - 1 ? " " : ""}
          </span>
        );
      })}
    </div>
  );
};
