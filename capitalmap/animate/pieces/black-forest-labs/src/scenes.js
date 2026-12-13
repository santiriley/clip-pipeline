// =====================================================================
//  SCENE — Black Forest Labs (Dec 11 Short): its FLUX models generate and edit images from words.
//  Facts from the Short's script. The prompt shown is an example, not a real customer's.
// =====================================================================
function scene() {
  paperSheet('pg', { ruled: false });
  ctx.save(); ctx.translate(70, 0); // the layout was built around x 470; this centres it on 540
  try { body(); } finally { ctx.restore(); }
}

function body() {
  const cu = TIMELINE.cues, prompt = 'pine hills at sunrise';
  capText('FLUX', 90, 400, 96, C.ink, { frac: ev(0.05, 0.3) });
  capText('words in, image out', 92, 460, 38, C.faded, { weight: 600, frac: ev(0.25, 0.4) });
  // the prompt box, typed into
  const p = popS(cu.type - 0.15);
  if (p > 0) {
    ctx.save(); ctx.translate(470, 580); ctx.scale(p, p);
    paint(rrectPts(-380 + 7, -55 + 7, 760, 110, 14), { fill: C.ink, line: false, key: 'psh' });
    paint(rrectPts(-380, -55, 760, 110, 14), { fill: '#FFFFFF', key: 'prompt', w: 4 });
    const n = Math.floor(clamp((TT - cu.type) / 1.3) * prompt.length);
    capText(prompt.slice(0, n) + ((B % 6 < 3 && n < prompt.length) ? '|' : ''), -340, 14, 40, C.ink, { mono: true, weight: 600 });
    ctx.restore();
  }
  ink([[470, 650], [470, 740]], { w: 8, key: 'arw', frac: ev(cu.arrow, 0.2) });
  ink([[440, 712], [470, 745], [500, 712]], { w: 8, key: 'arh', frac: ev(cu.arrow + 0.15, 0.15) });
  // the picture, drawn in: frame, sun, three hills, pines
  const fx = 110, fy = 770, fw = 720, fh = 560, k = ev(cu.draw, 1.4);
  if (k <= 0) return;
  paint(rrectPts(fx + 8, fy + 8, fw, fh, 10), { fill: C.ink, line: false, key: 'fsh' });
  paint(rrectPts(fx, fy, fw, fh, 10), { fill: '#FFF8EC', key: 'frame', w: 5 });
  ctx.save(); ctx.beginPath(); ctx.rect(fx, fy, fw, fh); ctx.clip();
  if (k > 0.1) paint(ellipsePts(fx + 520, fy + 190, 80, 80, 0, 40), { fill: '#F4C25B', key: 'sun', w: 4, tex: [{ k: 'pencil', c: '#E39B2E', al: 0.5, per: 60 }] });
  const hills = [[fy + 330, 0.15, '#9DC9A8'], [fy + 390, 0.35, '#5F9C6E'], [fy + 450, 0.55, '#2F6B45']];
  hills.forEach(([hy, t, c], i) => {
    if (k < t) return;
    const P = [[fx - 20, fy + fh + 20]];
    for (let x = fx - 20; x <= fx + fw + 20; x += 30) P.push([x, hy - 70 * Math.sin((x - fx) / fw * Math.PI * (1.2 + i * 0.4) + i)]);
    P.push([fx + fw + 20, fy + fh + 20]);
    paint(P, { fill: c, key: 'hill' + i, w: 4, tex: [{ k: 'hatch', a: 0.7 + i * 0.2, gap: 7, al: 0.3 }] });
  });
  for (let i = 0; i < 7; i++) {
    if (k < 0.7 + i * 0.04) continue;
    const R = RNG('pine', i), x = fx + 60 + i * 95 + R.r(-15, 15), y = fy + fh - 40 - R.r(0, 50), h = R.r(90, 140);
    paint([[x, y - h], [x + h * 0.32, y], [x - h * 0.32, y]], { fill: '#1F4D33', key: 'pine' + i, w: 3, tex: [{ k: 'hatch', a: 1.2, gap: 5, al: 0.35 }] });
  }
  ctx.restore();
}
