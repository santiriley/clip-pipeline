/**
 * Map pop-ins on the exact spoken word (Santi, Dec 12: "Add both", after a reel where numbers and stamps land on
 * the word that says them).
 *
 * The writer lists its map events with `at_seconds`, a guess made from the script at about 2.8 words a second,
 * before any voice exists. The real voice runs 2.2 to 2.7 words a second, so by the take a guess is seconds off, and
 * the Globe read `at`, which the writer never sets, so those events did not show at all. Here each event is moved
 * onto the word that says it: a number onto the start of the spoken number ("ten billion" for "$10B"), a place onto
 * its name. An event no word matches keeps its guess, stretched to the real length of the voice.
 */
import type { VisualBeat } from "./types";

export type TimedWord = { text: string; at: number };
export type WriterBeat = Omit<VisualBeat, "at"> & { at?: number; at_seconds?: number };

/** The writer's own pace guess (capmap/write.py asks for events against about 2.8 words a second). */
const WRITER_WPS = 2.8;
/** A pop lands this far before its word so it is fully in as the word is heard. */
const LEAD = 0.08;
/** The map shows one event at a time, so a guessed event waits this long after the one before it. */
const HOLD = 1.6;

const SMALL: Record<string, number> = {
  zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10,
  eleven: 11, twelve: 12, thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16, seventeen: 17, eighteen: 18,
  nineteen: 19, twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90,
};
const SCALE: Record<string, number> = { thousand: 1e3, million: 1e6, billion: 1e9, trillion: 1e12 };
const SUFFIX: Record<string, number> = { k: 1e3, m: 1e6, mm: 1e6, b: 1e9, bn: 1e9, t: 1e12 };

const bare = (w: string) => w.toLowerCase().replace(/[“”"'’()]/g, "").replace(/[.,;:!?]+$/, "");

/** A figure as written on screen or in a script: "$10B", "$140B+", "€660M", "2000", "40%", "1.5 billion". */
export const numberIn = (text: string): number | null => {
  const m = text.replace(/,/g, "").match(/(\d+(?:\.\d+)?)\s*(k|mm|m|bn|b|t|thousand|million|billion|trillion)?\b/i);
  if (!m) return null;
  const n = parseFloat(m[1]);
  const unit = (m[2] || "").toLowerCase();
  return n * (SUFFIX[unit] ?? SCALE[unit] ?? 1);
};

/** Each spoken number in a word list: where it starts and what it is worth ("one hundred forty billion" = 1.4e11). */
export const spokenNumbers = (words: { text: string }[]): { i: number; value: number }[] => {
  const out: { i: number; value: number }[] = [];
  let k = 0;
  while (k < words.length) {
    const first = bare(words[k].text);
    const parts = first.split("-");
    const digit = /^[$€£]?\d/.test(first);
    if (!digit && !parts.every((p) => p in SMALL)) {
      k++;
      continue;
    }
    const start = k;
    let total = 0;
    let group = 0;
    let saw = false;
    while (k < words.length) {
      const w = bare(words[k].text);
      if (/^[$€£]?\d/.test(w)) {
        if (saw && k > start) break; // "ten 2026": a new number
        const v = numberIn(w);
        if (v === null) break;
        group += v;
        saw = true;
        k++;
        if (v >= 1e3 && /[a-z]$/i.test(w)) break; // "$10B" is complete on its own
        continue;
      }
      const ps = w.split("-");
      if (ps.length && ps.every((p) => p in SMALL)) {
        group += ps.reduce((a, p) => a + SMALL[p], 0);
        saw = true;
        k++;
      } else if (w === "hundred" && saw) {
        group = (group || 1) * 100;
        k++;
      } else if (w in SCALE && saw) {
        total += (group || 1) * SCALE[w];
        group = 0;
        k++;
      } else if (w === "and" && saw && k + 1 < words.length && bare(words[k + 1].text) in SMALL) {
        k++;
      } else {
        break;
      }
    }
    if (saw) out.push({ i: start, value: total + group });
    if (k === start) k++;
  }
  return out;
};

const close = (a: number, b: number) => Math.abs(a - b) <= Math.max(0.02 * Math.abs(b), 0.5);

/** Indices of the words a beat can land on. */
const matches = (beat: WriterBeat, words: TimedWord[], numbers: { i: number; value: number }[]): number[] => {
  const want = numberIn(beat.text);
  if ((beat.kind === "count" || beat.kind === "tag") && want !== null) {
    return numbers.filter((n) => close(n.value, want)).map((n) => n.i);
  }
  const name = bare(beat.place || beat.text).split(/[\s,]+/).filter(Boolean);
  if (!name.length) return [];
  const out: number[] = [];
  for (let i = 0; i + name.length <= words.length; i++) {
    if (name.every((p, j) => bare(words[i + j].text).replace(/'s$/, "") === p)) out.push(i);
  }
  return out;
};

/**
 * The writer's events, each timed to the word that says it. `words` are every narration word with its time from
 * the start of the video; `spokenEnd` is when the voice stops.
 */
export const cueVisuals = (beats: WriterBeat[], words: TimedWord[], spokenEnd: number): VisualBeat[] => {
  const guessEnd = Math.max(1, words.length / WRITER_WPS);
  const stretch = words.length ? spokenEnd / guessEnd : 1;
  const numbers = spokenNumbers(words);
  const used = new Set<number>();
  let floor = -1;
  const out: VisualBeat[] = beats.map((b) => {
    const guess = b.at ?? (b.at_seconds !== undefined ? b.at_seconds * stretch : 0);
    const options = matches(b, words, numbers).filter((i) => !used.has(i));
    // Nearest to the guess, keeping the writer's order where it can.
    const ordered = options.filter((i) => words[i].at >= floor);
    const pool = ordered.length ? ordered : options;
    const pick = pool.sort((x, y) => Math.abs(words[x].at - guess) - Math.abs(words[y].at - guess))[0];
    const { at_seconds: _drop, ...rest } = b;
    void _drop;
    if (pick === undefined) return { ...rest, at: Math.max(0, guess), onWord: false } as VisualBeat;
    used.add(pick);
    floor = words[pick].at;
    return { ...rest, at: Math.max(0, words[pick].at - LEAD), onWord: true } as VisualBeat;
  });
  out.sort((a, b) => a.at - b.at);
  // A guess never cuts short the event before it (Blue Origin: a New York callout guessed 0.08 s after the $140B+
  // stamp hid the stamp). It waits its turn, and is dropped if waiting would run it into a word-timed event.
  const kept: VisualBeat[] = [];
  for (const [k, b] of out.entries()) {
    if (!b.onWord && kept.length) {
      const at = Math.max(b.at, kept[kept.length - 1].at + HOLD);
      const next = out.slice(k + 1).find((x) => x.onWord);
      if (next && at >= next.at) continue;
      kept.push({ ...b, at });
    } else kept.push(b);
  }
  return kept;
};
