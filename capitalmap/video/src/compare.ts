// Bar heights for the "compare" drawing. Valkai's chart (Dec 13) read "weeks" against "2-3 days": neither parsed as a
// plain number, so the bars fell back to growing left to right and the faster time drew as the taller bar. Times are
// now read as durations on one scale, and values that can't be read draw as equal bars instead of a made-up rise.

const DAY: Record<string, number> = {
  ms: 1 / 86_400_000, millisecond: 1 / 86_400_000,
  s: 1 / 86_400, sec: 1 / 86_400, second: 1 / 86_400,
  min: 1 / 1_440, minute: 1 / 1_440,
  h: 1 / 24, hr: 1 / 24, hour: 1 / 24,
  d: 1, day: 1,
  wk: 7, week: 7,
  mo: 30, month: 30,
  yr: 365, year: 365,
};

const UNIT = /(?<![a-z])(milliseconds?|ms|seconds?|secs?|s|minutes?|mins?|hours?|hrs?|h|days?|d|weeks?|wks?|months?|mos?|years?|yrs?)\b/i;

const unitDays = (u: string): number => {
  const k = u.toLowerCase();
  return DAY[k] ?? DAY[k.replace(/s$/, "")] ?? NaN;
};

const lastNumber = (v: string): number => {
  const t = v.replace(/,/g, "");
  const range = t.match(/(\d+(?:\.\d+)?)\s*(?:-|–|to)\s*(\d+(?:\.\d+)?)(?!.*\d)/);
  if (range) return (parseFloat(range[1]) + parseFloat(range[2])) / 2;
  const m = t.match(/(\d+(?:\.\d+)?)(?!.*\d)/);
  return m ? parseFloat(m[1]) : NaN;
};

/** A spoken time in days ("2-3 days" -> 2.5, "7 months" -> 210, "under 90 ms"), or NaN if it names no time unit.
 * A bare plural unit ("weeks", "months") counts as two of them; a bare singular ("a week") as one. */
export const durationDays = (v?: string): number => {
  if (!v) return NaN;
  const m = v.match(UNIT);
  if (!m) return NaN;
  const per = unitDays(m[1]);
  if (!Number.isFinite(per)) return NaN;
  const n = lastNumber(v.slice(0, (m.index ?? 0) + m[0].length));
  if (Number.isFinite(n)) return n * per;
  return /s$/i.test(m[1]) && m[1].length > 2 ? 2 * per : per;
};

/** A spoken amount ("$11M", "400x", "1.5 billion"), or NaN. Billions count as thousands of millions. */
export const amountIn = (v?: string): number => {
  if (!v) return NaN;
  const n = lastNumber(v);
  if (!Number.isFinite(n)) return NaN;
  return /billion|\d\s*bn?\b/i.test(v) ? n * 1000 : n;
};

/** Heights from 0 to 1 for two or three spoken values. All times: one time scale. Otherwise all amounts: one amount
 * scale. Anything else (a mix, or a value that isn't a figure): equal heights, so no bar claims to be bigger. */
export const barHeights = (values: (string | undefined)[]): number[] => {
  const n = values.length;
  const times = values.map(durationDays);
  const amounts = values.map(amountIn);
  const vals = times.every((v) => Number.isFinite(v) && v > 0) ? times
    : amounts.every((v) => Number.isFinite(v) && v > 0) && times.every((v) => !Number.isFinite(v)) ? amounts
    : null;
  if (!vals) return Array(n).fill(0.6);
  const max = Math.max(...vals);
  const min = Math.min(...vals);
  if (max / min > 8) return vals.map((v) => 0.1 + (0.9 * Math.log(v / min + 1)) / Math.log(max / min + 1));
  return vals.map((v) => Math.max(0.08, v / max));
};
