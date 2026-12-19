// Generic drawing kit. A style passes its palette and fonts and overrides the
// pieces that make it recognisable (background, map, cards, headline...).
import { clamp, lerp, strokeArc, dayX } from "./common.js";

export function makeSkin(P, over = {}) {
  const tone = n => P[n] || n;
  const text = (st, s, x, y, o) => st.drawText(s, x, y, { align: "center", baseline: "middle", ...o });
  const safeX = (st, x, half) => clamp(x, st.safe.left + half, st.safe.right - half);
  const measure = (st, s, size, family, weight = 800) => { st.ctx.font = `${weight} ${size}px ${family}`; return st.ctx.measureText(s).width; };

  const K = {
    bg: P.bg, captionFamily: P.heavy, captionOn: P.capOn, captionOff: P.capOff, captionY: 1610, captionSize: 52,
    captionPlate: P.capPlate ? (ctx, x, y, w, h) => { ctx.save(); ctx.fillStyle = P.capPlate; ctx.beginPath(); ctx.roundRect(x - w / 2, y - h / 2, w, h, P.radius ?? 14); ctx.fill(); ctx.restore(); } : null,

    background(st) { const c = st.ctx; c.fillStyle = P.bg; c.fillRect(0, 0, st.W, st.H); },

    headline(st, kicker, title, a, y) {
      if (a <= 0) return;
      text(st, kicker, 540, y - 70, { size: 32, weight: 700, family: P.mono, color: tone("accent"), alpha: a, letterSpacing: 4 });
      text(st, title, 540, y, { size: 64, weight: 900, family: P.heavy, color: tone("title"), alpha: a, maxWidth: st.safe.w });
    },

    card(st, x, y, w, h, a, inner) {
      if (a <= 0) return; const c = st.ctx;
      c.save(); c.globalAlpha = a;
      c.fillStyle = P.cardShadow; c.beginPath(); c.roundRect(x + P.shadowOff, y + P.shadowOff, w, h, P.radius ?? 18); c.fill();
      c.fillStyle = P.cardFill; c.beginPath(); c.roundRect(x, y, w, h, P.radius ?? 18); c.fill();
      if (P.cardLine) { c.strokeStyle = P.cardLine; c.lineWidth = P.cardLineW ?? 4; c.stroke(); }
      c.restore(); inner && inner();
    },

    label(st, s, x, y, size, t, a) { if (a > 0) text(st, s, x, y, { size, weight: 900, family: P.heavy, color: tone(t === "ink" ? "cardInk" : t), alpha: a }); },

    lines(st, x, y, w, n, a) {
      const c = st.ctx; c.save(); c.globalAlpha = a * .5; c.fillStyle = P.cardFaded;
      for (let i = 0; i < n; i++) { c.beginPath(); c.roundRect(x, y + i * 26, w * (i === n - 1 ? .6 : 1), 10, 5); c.fill(); }
      c.restore();
    },

    stamp(st, s, x, y, rot, a, t) {
      if (a <= 0) return; const c = st.ctx; c.save(); c.globalAlpha = clamp(a);
      c.translate(x, y); c.rotate(rot * Math.PI / 180); c.scale(a, a);
      const w = measure(st, s, 56, P.heavy, 900) + 60;
      c.strokeStyle = tone(t); c.lineWidth = 8; c.beginPath(); c.roundRect(-w / 2, -50, w, 100, 10); c.stroke();
      c.fillStyle = tone(t); c.font = `900 56px ${P.heavy}`; c.textAlign = "center"; c.textBaseline = "middle"; c.fillText(s, 0, 4);
      c.restore();
    },

    weekStrip(st, x, y, w, days, a) {
      const c = st.ctx, n = 8, gap = 12, bw = (w - gap * (n - 1)) / n;
      c.save(); c.globalAlpha = a;
      for (let i = 0; i < n; i++) {
        const bx = x + i * (bw + gap), crossed = days >= i + .5;
        c.fillStyle = i === 7 && days >= 6.9 ? tone("green") : P.boxFill; c.beginPath(); c.roundRect(bx, y - bw / 2, bw, bw, 10); c.fill();
        c.strokeStyle = P.boxLine; c.lineWidth = 4; c.stroke();
        if (crossed && i < 7) { c.strokeStyle = tone("red"); c.lineWidth = 7; c.beginPath(); c.moveTo(bx + 18, y - bw / 2 + 18); c.lineTo(bx + bw - 18, y + bw / 2 - 18); c.stroke(); }
      }
      c.restore();
      text(st, "DAY 0", x + bw / 2, y + bw / 2 + 40, { size: 34, weight: 700, family: P.mono, color: P.subInk, alpha: a });
      text(st, "DAY 7", x + w - bw / 2, y + bw / 2 + 40, { size: 34, weight: 700, family: P.mono, color: P.subInk, alpha: a });
    },

    bigNumber(st, s, x, y, size, t, a) { if (a > 0) text(st, s, x, y, { size: size * clamp(a, .6, 1.2), weight: 900, family: P.heavy, color: tone(t === "ink" ? "title" : t), alpha: clamp(a) }); },

    map(st, c, paths, cam, hi) {
      c.fillStyle = P.water; c.fillRect(-2000, -2000, 6000, 6000);
      for (const { name, p } of paths) {
        const h = hi[name] || 0;
        c.fillStyle = h > 0 ? mix(P.land, name === "Germany" ? P.landHi2 : P.landHi1, h) : P.land;
        c.fill(p);
      }
      c.strokeStyle = P.border; c.lineWidth = 1.6 / cam.z; for (const { p } of paths) c.stroke(p);
    },

    arc(st, c, arc, k, a) {
      c.save(); c.strokeStyle = P.arc; c.lineWidth = 9; c.lineCap = "round"; c.setLineDash(P.arcDash || []);
      const head = strokeArc(c, arc, k); c.setLineDash([]);
      c.fillStyle = P.arc; c.beginPath(); c.arc(head[0], head[1], 14, 0, Math.PI * 2); c.fill(); c.restore();
    },

    pin(st, p, title, sub, a, side) {
      if (a <= 0) return; const c = st.ctx;
      c.save(); c.globalAlpha = a;
      c.fillStyle = P.pin; c.strokeStyle = P.pinRing; c.lineWidth = 6;
      c.beginPath(); c.arc(p[0], p[1], 16, 0, Math.PI * 2); c.fill(); c.stroke();
      const w = Math.max(measure(st, title, 44, P.heavy, 900), measure(st, sub, 30, P.sans, 600)) + 50;
      const bx = safeX(st, p[0], w / 2), by = p[1] - 120;
      c.strokeStyle = P.leader; c.lineWidth = 3; c.beginPath(); c.moveTo(p[0], p[1] - 18); c.lineTo(bx, by + 50); c.stroke();
      K.tag(c, bx - w / 2, by - 50, w, 100);
      c.restore();
      text(st, title, bx, by - 16, { size: 44, weight: 900, family: P.heavy, color: P.tagInk, alpha: a });
      text(st, sub, bx, by + 26, { size: 30, weight: 600, family: P.sans, color: P.tagSub, alpha: a });
    },
    tag(c, x, y, w, h) {
      c.fillStyle = P.cardShadow; c.beginPath(); c.roundRect(x + P.shadowOff * .6, y + P.shadowOff * .6, w, h, P.radius ?? 14); c.fill();
      c.fillStyle = P.tagFill; c.beginPath(); c.roundRect(x, y, w, h, P.radius ?? 14); c.fill();
      if (P.cardLine) { c.strokeStyle = P.cardLine; c.lineWidth = 3; c.stroke(); }
    },

    chip(st, s, x, y, a, t) {
      if (a <= 0) return; const c = st.ctx, w = measure(st, s, 44, P.heavy, 900) + 56, bx = safeX(st, x, w / 2);
      c.save(); c.globalAlpha = clamp(a); c.translate(bx, y); c.scale(clamp(a, 0, 1.15), clamp(a, 0, 1.15));
      c.fillStyle = tone(t); c.beginPath(); c.roundRect(-w / 2, -40, w, 80, 40); c.fill(); c.restore();
      text(st, s, bx, y + 2, { size: 44, weight: 900, family: P.heavy, color: P.chipInk, alpha: clamp(a) });
    },

    banner(st, s, y, a) {
      const c = st.ctx; c.save(); c.globalAlpha = a; c.fillStyle = P.bannerFill; c.fillRect(72, y - 55, 936, 110); c.restore();
      text(st, s, 540, y, { size: 50, weight: 900, family: P.heavy, color: P.bannerInk, alpha: a, maxWidth: 880 });
    },

    row(st, x, y, w, k, v, a, t) {
      if (a <= 0) return; const c = st.ctx;
      c.save(); c.globalAlpha = a * .35; c.fillStyle = P.cardFaded; c.fillRect(x, y + 62, w, 3); c.restore();
      text(st, k.toUpperCase(), x, y, { align: "left", size: 34, weight: 700, family: P.mono, color: P.cardFaded, alpha: a, letterSpacing: 3 });
      text(st, v, x + w, y, { align: "right", size: 62, weight: 900, family: P.heavy, color: t === "faded" ? P.cardFaded : P.cardInk, alpha: a });
    },

    strike(st, x, y, w, a) {
      const c = st.ctx; c.save(); c.strokeStyle = P.red; c.lineWidth = 8; c.lineCap = "round"; c.globalAlpha = 1;
      c.beginPath(); c.moveTo(x + 310 - w * a, y); c.lineTo(x + 310, y); c.stroke(); c.restore();
    },

    timeline(st, y, a, sweep) {
      const c = st.ctx; c.save(); c.globalAlpha = a;
      c.strokeStyle = P.axis; c.lineWidth = 6; c.beginPath(); c.moveTo(dayX(0), y); c.lineTo(dayX(7), y); c.stroke();
      c.strokeStyle = P.green; c.lineWidth = 14; c.lineCap = "round"; c.beginPath(); c.moveTo(dayX(0), y); c.lineTo(dayX(sweep), y); c.stroke();
      for (let i = 0; i <= 7; i++) { c.fillStyle = sweep >= i ? P.green : P.axis; c.beginPath(); c.arc(dayX(i), y, i % 7 ? 10 : 18, 0, Math.PI * 2); c.fill(); }
      c.restore();
      for (let i = 0; i <= 7; i++) text(st, String(i), dayX(i), y + 60, { size: 34, weight: 700, family: P.mono, color: P.subInk, alpha: a });
    },

    event(st, x, y, title, sub, t, dir, a) {
      if (a <= 0) return; const up = dir === "up", w = Math.max(measure(st, title, 44, P.heavy, 900), measure(st, sub, 30, P.sans, 600)) + 50;
      const bx = clamp(x, 72 + w / 2, 1008 - w / 2), by = up ? y - 190 : y + 230;
      const c = st.ctx; c.save(); c.globalAlpha = clamp(a);
      c.strokeStyle = tone(t); c.lineWidth = 5; c.beginPath(); c.moveTo(x, y); c.lineTo(x, up ? by + 50 : by - 50); c.stroke();
      K.tag(c, bx - w / 2, by - 50, w, 100); c.fillStyle = tone(t); c.fillRect(bx - w / 2, up ? by + 42 : by - 50, w, 8); c.restore();
      text(st, title, bx, by - 14, { size: 44, weight: 900, family: P.heavy, color: P.tagInk, alpha: clamp(a) });
      text(st, sub, bx, by + 26, { size: 30, weight: 600, family: P.sans, color: P.tagSub, alpha: clamp(a) });
    },

    source(st, s, x, y, a) { text(st, s, x, y, { size: 34, weight: 600, family: P.sans, color: P.subInk, alpha: a }); },

    docIcon(st, x, y, a, t) {
      if (a <= 0) return; const c = st.ctx; c.save(); c.globalAlpha = clamp(a); c.translate(x + 120, y + 160); c.scale(clamp(a, 0, 1.1), clamp(a, 0, 1.1));
      c.fillStyle = P.cardShadow; c.fillRect(-120 + P.shadowOff, -160 + P.shadowOff, 240, 320);
      c.fillStyle = P.cardFill; c.fillRect(-120, -160, 240, 320); if (P.cardLine) { c.strokeStyle = P.cardLine; c.lineWidth = 4; c.strokeRect(-120, -160, 240, 320); }
      c.fillStyle = P.cardFaded; for (let i = 0; i < 5; i++) c.fillRect(-80, -100 + i * 36, i === 4 ? 90 : 160, 10);
      c.strokeStyle = tone(t); c.lineWidth = 6; c.beginPath(); c.arc(50, 100, 32, 0, Math.PI * 2); c.stroke();
      c.restore();
    },

    deckSwap(st, x, y, swap, a) {
      const c = st.ctx, w = 560, h = 340;
      c.save(); c.globalAlpha = a * (1 - swap * .75); c.translate(x - swap * 150, y + swap * 40); c.rotate(-swap * .12);
      c.fillStyle = P.cardShadow; c.fillRect(-w / 2 + P.shadowOff, -h / 2 + P.shadowOff, w, h);
      c.fillStyle = P.cardFill; c.fillRect(-w / 2, -h / 2, w, h); if (P.cardLine) { c.strokeStyle = P.cardLine; c.lineWidth = 4; c.strokeRect(-w / 2, -h / 2, w, h); }
      c.fillStyle = P.cardFaded; c.fillRect(-200, 40, 60, 80); c.fillRect(-120, 0, 60, 120); c.fillRect(-40, -40, 60, 160);
      c.restore();
      text(st, "PITCH DECK", x - swap * 150, y - 110 + swap * 40, { size: 40, weight: 900, family: P.heavy, color: P.cardInk, alpha: a * (1 - swap * .75) });
      if (swap > 0) {
        c.save(); c.globalAlpha = a * swap; c.translate(x + 60, y + 30 - (1 - swap) * 80); c.rotate(.05);
        c.fillStyle = P.cardShadow; c.fillRect(-180 + P.shadowOff, -220 + P.shadowOff, 360, 440);
        c.fillStyle = P.cardFill; c.fillRect(-180, -220, 360, 440); if (P.cardLine) { c.strokeStyle = P.cardLine; c.lineWidth = 4; c.strokeRect(-180, -220, 360, 440); }
        c.fillStyle = P.cardFaded; for (let i = 0; i < 4; i++) c.fillRect(-130, -60 + i * 40, 260, 10);
        c.restore();
        text(st, "GOV'T CONTRACT", x + 60, y - 130 - (1 - swap) * 80, { size: 40, weight: 900, family: P.heavy, color: P.red, alpha: a * swap });
      }
    },

    flow(st, y, [l, r], mid, a, k) {
      if (a <= 0) return; const c = st.ctx, lw = 380;
      K.card(st, 72, y - 70, lw, 140, a, null); K.card(st, 1008 - lw, y - 70, lw, 140, a * clamp(k * 1.3), null);
      text(st, l, 72 + lw / 2, y, { size: 42, weight: 900, family: P.heavy, color: P.cardInk, alpha: a, maxWidth: lw - 30 });
      text(st, r, 1008 - lw / 2, y, { size: 42, weight: 900, family: P.heavy, color: P.cardInk, alpha: a * clamp(k * 1.3), maxWidth: lw - 30 });
      c.save(); c.globalAlpha = a; c.strokeStyle = P.green; c.lineWidth = 10; c.lineCap = "round";
      const x0 = 72 + lw + 12, x1 = lerp(x0, 1008 - lw - 20, k);
      c.beginPath(); c.moveTo(x0, y); c.lineTo(x1, y); c.stroke();
      c.beginPath(); c.moveTo(x1 - 18, y - 16); c.lineTo(x1, y); c.lineTo(x1 - 18, y + 16); c.stroke(); c.restore();
      text(st, mid, (x0 + 1008 - lw) / 2, y - 120, { size: 40, weight: 800, family: P.mono, color: P.subInk, alpha: a * k });
    },

    race(st, y, labels, ks, a) {
      const c = st.ctx, x0 = 110, w = 860;
      labels.forEach((lab, i) => {
        const yy = y + i * 260;
        text(st, lab, x0, yy - 70, { align: "left", size: 44, weight: 900, family: P.heavy, color: P.title, alpha: a });
        c.save(); c.globalAlpha = a; c.fillStyle = P.track; c.beginPath(); c.roundRect(x0, yy - 30, w, 60, 30); c.fill();
        c.fillStyle = i ? P.faded : P.green; c.beginPath(); c.roundRect(x0, yy - 30, Math.max(60, w * ks[i]), 60, 30); c.fill(); c.restore();
      });
      text(st, "sets the pace", x0 + w, y + 70, { align: "right", size: 34, weight: 700, family: P.mono, color: P.subInk, alpha: a * clamp(ks[0] * 2 - 1) });
    },

    question(st, s, a, dt) {
      K.card(st, 100, 520, 880, 620, a * easeIn(dt), null);
      text(st, "THE QUESTION", 540, 620, { size: 34, weight: 700, family: P.mono, color: P.red, alpha: a, letterSpacing: 4 });
      st.drawParagraph ? st.drawParagraph(s, 540, 720, 760, 84, { size: 66, weight: 900, family: P.heavy, color: P.cardInk, align: "center", alpha: a })
        : text(st, s, 540, 800, { size: 50, color: P.cardInk });
      const k = clamp((dt - 1.2) / .5);
      K.chip(st, "CONTRACT FIRST", 330, 1260, a * k, "green"); K.chip(st, "ROUND FIRST", 750, 1260, a * clamp((dt - 1.5) / .5), "faded");
    },
    ...over,
  };
  return K;
}
const easeIn = t => clamp(t / .4);
export function mix(a, b, k) {
  const pa = hex(a), pb = hex(b);
  return `rgb(${pa.map((v, i) => Math.round(v + (pb[i] - v) * clamp(k))).join(",")})`;
}
function hex(h) { h = h.replace("#", ""); return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16)); }
