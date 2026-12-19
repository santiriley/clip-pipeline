// Shared choreography for the Arondite test. Each style passes a "skin" that
// decides how things look; the beats, timing and facts stay identical so the
// three renders compare looks, not scripts.
import DATA from "./data.js";

export { DATA };
export const S = i => DATA.sentences[i];
export const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
export const lerp = (a, b, t) => a + (b - a) * t;
export const easeOut = t => 1 - Math.pow(1 - clamp(t), 3);
export const easeInOut = t => { t = clamp(t); return t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };
export const back = t => { t = clamp(t); const c = 1.6; return 1 + (c + 1) * Math.pow(t - 1, 3) + c * Math.pow(t - 1, 2); };
// progress of t through [a, a+d]
export const prog = (t, a, d = .5) => clamp((t - a) / d);
// visible window with fade in/out
export function win(t, a, b, fin = .35, fout = .3) {
  if (t < a || t > b) return 0;
  return Math.min(easeOut((t - a) / fin), easeOut((b - t) / fout));
}

// Beat windows keyed to sentence starts (seconds)
export const BEATS = {
  contract: [0, S(1).start],
  week: [S(1).start, S(2).start - .1],
  map: [S(2).start - .3, S(6).start + .1],
  terms: [S(6).start, S(9).start],
  timeline: [S(9).start, S(11).start],
  plural: [S(11).start, S(13).start],
  take: [S(13).start, S(16).start],
  pace: [S(16).start, S(17).start],
  question: [S(17).start, DATA.duration],
};

// Map camera: Europe overview, push to London, pull back to London+Munich.
const L = DATA.map.london, M = DATA.map.munich;
const KEYS = [
  { t: S(2).start - .3, x: 560, y: 1000, z: .92 },
  { t: S(2).start + 1.6, x: L[0] + 40, y: L[1] + 10, z: 2.0 },
  { t: S(4).start, x: L[0] + 40, y: L[1] + 10, z: 2.0 },
  { t: S(4).start + 1.8, x: (L[0] + M[0]) / 2, y: (L[1] + M[1]) / 2 + 20, z: 1.45 },
  { t: S(6).start, x: (L[0] + M[0]) / 2, y: (L[1] + M[1]) / 2 + 40, z: 1.38 },
];
export function camera(t) {
  if (t <= KEYS[0].t) return KEYS[0];
  for (let i = 0; i < KEYS.length - 1; i++) {
    const a = KEYS[i], b = KEYS[i + 1];
    if (t <= b.t) {
      const k = easeInOut((t - a.t) / (b.t - a.t));
      return { x: lerp(a.x, b.x, k), y: lerp(a.y, b.y, k), z: lerp(a.z, b.z, k) };
    }
  }
  return KEYS[KEYS.length - 1];
}
// map point -> screen point under camera (screen centre 540, 900)
export const project = (cam, p) => [540 + (p[0] - cam.x) * cam.z, 900 + (p[1] - cam.y) * cam.z];

let paths = null;
export function countryPaths() {
  if (!paths) paths = Object.entries(DATA.map.countries).map(([name, d]) => ({ name, p: new Path2D(d) }));
  return paths;
}
export function applyCamera(ctx, cam) {
  ctx.translate(540, 900); ctx.scale(cam.z, cam.z); ctx.translate(-cam.x, -cam.y);
}

// Quadratic arc from a to b, drawn up to fraction k. Returns head point.
export function arcPoints(a, b, lift = .35) {
  const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
  const dx = b[0] - a[0], dy = b[1] - a[1];
  return { a, b, c: [mx - dy * lift, my + dx * lift - Math.hypot(dx, dy) * lift] };
}
export function strokeArc(ctx, arc, k) {
  const { a, b, c } = arc; const n = 48; ctx.beginPath();
  let head = a;
  for (let i = 0; i <= n * k; i++) {
    const u = i / n;
    const x = (1 - u) * (1 - u) * a[0] + 2 * (1 - u) * u * c[0] + u * u * b[0];
    const y = (1 - u) * (1 - u) * a[1] + 2 * (1 - u) * u * c[1] + u * u * b[1];
    i ? ctx.lineTo(x, y) : ctx.moveTo(x, y); head = [x, y];
  }
  ctx.stroke(); return head;
}

// Word-timed captions: chunks of up to 4 words inside a sentence.
const CHUNKS = (() => {
  const out = []; let cur = null;
  DATA.words.forEach(w => {
    if (!cur || cur.sent !== w.sent || cur.words.length >= 4 || /[.,:?]$/.test(cur.words[cur.words.length - 1].text) && cur.words.length >= 2) {
      cur = { sent: w.sent, words: [] }; out.push(cur);
    }
    cur.words.push(w);
  });
  out.forEach(c => { c.start = c.words[0].start; c.end = c.words[c.words.length - 1].end + .12; });
  return out;
})();
export function activeChunk(t) { return CHUNKS.find(c => t >= c.start - .05 && t < c.end); }
export function drawWordCaption(st, t, skin) {
  const c = activeChunk(t); if (!c) return;
  const ctx = st.ctx, y = skin.captionY ?? 1600, size = skin.captionSize ?? 54;
  ctx.font = `${skin.captionWeight ?? 800} ${size}px ${skin.captionFamily}`;
  const words = c.words.map(w => w.text.replace(/[,.:]$/, ""));
  const space = size * .3;
  const widths = words.map(w => ctx.measureText(w).width);
  let total = widths.reduce((a, b) => a + b, 0) + space * (words.length - 1);
  const scale = Math.min(1, (st.safe.w - 60) / total);
  let x = 540 - total * scale / 2;
  if (skin.captionPlate) skin.captionPlate(ctx, 540, y, total * scale + 56, size * 1.5);
  words.forEach((w, i) => {
    const on = t >= c.words[i].start - .04;
    const fs = size * scale;
    st.drawText(w, x + widths[i] * scale / 2, y, {
      size: fs, weight: skin.captionWeight ?? 800, family: skin.captionFamily, align: "center", baseline: "middle",
      color: on ? skin.captionOn : skin.captionOff, role: "caption",
    });
    x += (widths[i] + space) * scale;
  });
}

// Day positions for the one-week timeline (8 boxes: day 0..7)
export function dayX(i, left = 120, right = 960) { return lerp(left, right, i / 7); }

export function meta(id, title, skin) {
  return {
    id, title, duration: DATA.duration, fps: 30, bg: skin.bg,
    chapters: [
      { start: 0, title: "Contract first" }, { start: BEATS.map[0], title: "London and Munich" },
      { start: BEATS.terms[0], title: "The terms" }, { start: BEATS.timeline[0], title: "One week" },
      { start: BEATS.take[0], title: "The read" },
    ],
    captions: [],
    events: [
      { t: .25, sfx: "stamp" }, { t: S(1).start + 1.2, sfx: "data_tick" }, { t: BEATS.map[0], sfx: "whoosh" },
      { t: S(4).start + .4, sfx: "pop" }, { t: BEATS.terms[0], sfx: "paper_flip" }, { t: S(10).start + 2.4, sfx: "marker" },
      { t: S(10).start + 5.6, sfx: "stamp" }, { t: BEATS.take[0], sfx: "whoosh" }, { t: BEATS.question[0], sfx: "chime" },
    ],
  };
}
