/** A spoken word, in seconds from the start of its scene (already shifted by any audio trim). */
export type Mark = { start: number; end: number };

const ease = (u: number) => {
  const x = Math.min(1, Math.max(0, u));
  return x * x * (3 - 2 * x);
};

/**
 * How many words are finished, plus a 0..1 glide through the word being spoken.
 * The edge holds at a word boundary during a pause, then moves again when the next word starts,
 * so it lands as the word is said instead of jumping on the frame the timestamp is crossed.
 */
export function spokenUnits(words: Mark[], t: number): number {
  if (!words.length || t <= words[0].start) return 0;
  for (let i = 0; i < words.length; i++) {
    const w = words[i];
    const next = words[i + 1];
    const resume = next ? next.start : Number.POSITIVE_INFINITY;
    const end = Math.max(w.start + 0.04, w.end);
    if (t < resume) {
      if (t >= end) return Math.min(words.length, i + 1);
      return i + ease((t - w.start) / (end - w.start));
    }
  }
  return words.length;
}

/** How far the highlight has travelled, in words. 2.4 means two words full and the third 40% filled. */
export function timeLit(wordCount: number, frac: number, start = 0.05, end = 0.9): number {
  const span = Math.max(0.001, end - start);
  const u = Math.min(1, Math.max(0, (frac - start) / span));
  return u * wordCount;
}

export type Paint = { fill: number; bridge: boolean };

/**
 * Per-word fill. `lit` is fractional, so the current word fills across its width instead of snapping on.
 * The bridge is drawn for every fully filled word that has a word after it, including the last fully lit one.
 */
export function wordPaint(count: number, lit: number): Paint[] {
  return Array.from({ length: count }, (_, i) => {
    const fill = Math.min(1, Math.max(0, lit - i));
    return { fill, bridge: i + 1 < count && fill >= 1 };
  });
}

/** Solid once a word is full; a left-to-right gradient while it is the word in progress. */
export function fillBackground(fill: number, color: string): string {
  if (fill <= 0) return "transparent";
  if (fill >= 1) return color;
  const pct = (fill * 100).toFixed(2);
  return `linear-gradient(90deg, ${color} ${pct}%, transparent ${pct}%)`;
}
