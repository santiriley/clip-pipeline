import assert from "node:assert/strict";
import { cueVisuals, numberIn, spokenNumbers } from "./src/cues.ts";

const W = (s: string) => s.split(" ").map((text) => ({ text }));

assert.equal(numberIn("$10B"), 1e10);
assert.equal(numberIn("$140B+"), 1.4e11);
assert.equal(numberIn("€660M"), 6.6e8);
assert.equal(numberIn("2000"), 2000);
assert.equal(numberIn("New York"), null);

assert.deepEqual(spokenNumbers(W("outsiders put in ten billion dollars.")), [{ i: 3, value: 1e10 }]);
assert.deepEqual(spokenNumbers(W("valuing it above one hundred forty billion. Bezos led.")), [{ i: 3, value: 1.4e11 }]);
assert.deepEqual(spokenNumbers(W("just over three billion")), [{ i: 2, value: 3e9 }]);
assert.deepEqual(spokenNumbers(W("raised $40M from twenty-six angels")), [{ i: 1, value: 4e7 }, { i: 3, value: 26 }]);
assert.deepEqual(spokenNumbers(W("six hundred and sixty million")), [{ i: 0, value: 6.6e8 }]);
assert.deepEqual(spokenNumbers(W("one bet is data centers")), [{ i: 0, value: 1 }]);

// A voice slower than the writer's guess: numbers and places move onto their words; a beat no word says keeps its
// guess, stretched to the voice's real length.
const text = "Bezos funded it himself. But outsiders put in ten billion dollars. It is valued above one hundred forty billion. Coatue in New York led.";
const words = text.split(" ").map((t, i) => ({ text: t, at: i * 0.5 }));
const end = words.length * 0.5;
const out = cueVisuals(
  [
    { at_seconds: 0, kind: "fill", text: "United States", place: "" },
    { at_seconds: 2.0, kind: "count", text: "$10B", place: "" },
    { at_seconds: 3.5, kind: "tag", text: "$140B+", place: "" },
    { at_seconds: 6.0, kind: "callout", text: "New York", place: "New York" },
  ],
  words,
  end,
);
const by = (t: string) => out.find((b) => b.text === t)!;
assert.equal(by("$10B").at, 8 * 0.5 - 0.08); // "ten"
assert.equal(by("$10B").onWord, true);
assert.equal(by("$140B+").at, 15 * 0.5 - 0.08); // "one hundred forty billion"
assert.equal(by("New York").at, 21 * 0.5 - 0.08);
assert.equal(by("United States").onWord, false);
assert.ok(out.every((b) => !("at_seconds" in b)));
for (let i = 1; i < out.length; i++) assert.ok(out[i].at >= out[i - 1].at);
// A guess that lands right after a word-timed stamp waits its turn instead of hiding it.
const crowd = cueVisuals(
  [
    { at_seconds: 3.5, kind: "tag", text: "$140B+", place: "" },
    { at_seconds: 15.1, kind: "callout", text: "Miami", place: "Miami" },
    { at_seconds: 7.6, kind: "callout", text: "Seattle", place: "Seattle" },
  ],
  words,
  end,
);
const stamp = crowd.find((b) => b.text === "$140B+")!;
assert.equal(stamp.onWord, true);
assert.ok(crowd.find((b) => b.text === "Seattle")!.at >= stamp.at + 1.6);
for (let i = 1; i < crowd.length; i++) assert.ok(crowd[i].at - crowd[i - 1].at >= 1.6 || crowd[i].onWord);
console.log("cues ok");
