import assert from "node:assert/strict";
import { displayDate } from "./src/dates.ts";
import { hasMedia } from "./src/media.ts";
import { spokenUnits, timeLit, wordPaint } from "./src/highlight.ts";

const near = (a: number, b: number) => assert.ok(Math.abs(a - b) < 0.02, `${a} vs ${b}`);

const words = [
  { start: 0, end: 0.3 },
  { start: 0.3, end: 0.6 },
  { start: 0.8, end: 1.1 },
];

// Midway through the second word: one full word plus a fraction, not a jump to 2.
near(spokenUnits(words, 0.45), 1.5);

// A pause holds on the word that just finished instead of sliding through the gap.
assert.equal(spokenUnits(words, 0.7), 2);

const paints = wordPaint(4, 2.4);
assert.equal(paints[0].fill, 1);
assert.equal(paints[0].bridge, true);
assert.equal(paints[1].fill, 1);
// The last fully lit word still draws the bridge into the word that is only partly filled.
assert.equal(paints[1].bridge, true);
near(paints[2].fill, 0.4);
assert.equal(paints[2].bridge, false);
assert.equal(paints[3].fill, 0);
assert.equal(paints[3].bridge, false);

// A finished line bridges every word except the final one, which has nothing after it.
const done = wordPaint(3, 3);
assert.equal(done[1].bridge, true);
assert.equal(done[2].fill, 1);
assert.equal(done[2].bridge, false);

// The old Math.round path is gone: halfway across the sentence is half the words, not a whole step.
near(timeLit(10, 0.5, 0.05, 0.9), 10 * ((0.5 - 0.05) / 0.85));

assert.equal(hasMedia(undefined), false);
assert.equal(hasMedia({}), false);
assert.equal(hasMedia({ image: "" }), false);
assert.equal(hasMedia({ image: "   ", video: "" }), false);
assert.equal(hasMedia({ image: "episodes/still.png" }), true);
assert.equal(hasMedia({ video: "episodes/clip.mp4" }), true);

assert.equal(displayDate("Dec 10, 2026"), "DEC 10, 2026");
assert.equal(displayDate("10 DEC 2026"), "DEC 10, 2026");
assert.equal(displayDate("2026-12-10T12:00:00Z"), "DEC 10, 2026");
