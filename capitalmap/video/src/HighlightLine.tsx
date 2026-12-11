import React from "react";
import { fillBackground, spokenUnits, timeLit, wordPaint } from "./highlight";
import { C } from "./theme";
import { Word } from "./types";

/**
 * The headline highlight. Progress is fractional across the current word, and the boxShadow bridge is drawn on
 * every fully filled word that still has a word after it (the last lit word included).
 */
export const HighlightLine: React.FC<{
  text: string;
  words: Word[];
  t: number;
  frac: number;
  /** Sentence window for a b-roll beat. Times stay in scene seconds. */
  from?: number;
  to?: number;
  bridge?: string;
  litEnd?: number;
  /** Highlighter colour: the light brand green on white cards, a see-through green on dark ones. */
  color?: string;
}> = ({ text, words, t, frac, from, to, bridge = "12px 0 0", litEnd = 0.9, color = C.hi }) => {
  const tokens = text.split(/\s+/).filter(Boolean);
  const slice = words.filter((w) => (from === undefined || w.end > from) && (to === undefined || w.start < to));
  const lit = slice.length ? (spokenUnits(slice, t) / slice.length) * tokens.length : timeLit(tokens.length, frac, 0.05, litEnd);
  const paints = wordPaint(tokens.length, lit);
  return (
    <>
      {tokens.map((w, i) => (
        <span
          key={i}
          style={{
            background: fillBackground(paints[i].fill, color),
            boxShadow: paints[i].bridge ? `${bridge} ${color}` : "none",
            padding: "0 2px",
          }}
        >
          {w}
          {i < tokens.length - 1 ? " " : ""}
        </span>
      ))}
    </>
  );
};
