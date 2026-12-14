import assert from "node:assert/strict";
import { amountIn, barHeights, durationDays } from "./src/compare.ts";

const near = (a: number, b: number) => assert.ok(Math.abs(a - b) < 1e-6, `${a} vs ${b}`);

// Times on one scale.
near(durationDays("2-3 days"), 2.5);
near(durationDays("weeks"), 14);
near(durationDays("a week"), 7);
near(durationDays("7 months"), 210);
near(durationDays("under 90 ms"), 90 / 86_400_000);
assert.ok(Number.isNaN(durationDays("$11M")));
assert.ok(Number.isNaN(durationDays("400x")));
assert.ok(Number.isNaN(durationDays("2,000 users")));  // the s in "users" is not seconds
assert.ok(Number.isNaN(durationDays("")));

near(amountIn("$1.5B"), 1500);
near(amountIn("$11M"), 11);

// Valkai, Dec 13: "weeks" before, "2-3 days" with Valkai. The faster time must draw as the shorter bar.
const [before, after] = barHeights(["weeks", "2-3 days"]);
assert.ok(after < before, `2-3 days (${after}) should draw shorter than weeks (${before})`);

// Amounts still rise with the figure.
const [small, big] = barHeights(["$10M", "$40M"]);
assert.ok(big > small);

// Nothing readable, or a time against an amount: level bars, no invented rise.
assert.deepEqual(barHeights(["slow", "fast"]), [0.6, 0.6]);
assert.deepEqual(barHeights(["3 days", "$5M"]), [0.6, 0.6]);

// Every height stays on the page.
for (const h of [...barHeights(["1 hour", "3 years"]), ...barHeights(["1x", "400x"])]) assert.ok(h > 0 && h <= 1);
console.log("compare ok");
