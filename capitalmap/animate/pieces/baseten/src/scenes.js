// =====================================================================
//  SCENE — Baseten (Dec 5 Short): "the plumbing underneath AI products, not the products themselves".
//  Facts from the Short's script: Crunchbase files Baseten under AI infrastructure.
// =====================================================================
function scene() {
  paperSheet('pg', { ruled: false });
  const cu = TIMELINE.cues, appY = 420, cols = [200, 470, 740];
  capText('AI PRODUCTS', 470, appY - 30, 40, C.faded, { mono: true, weight: 700, align: 'center', frac: ev(cu.apps, 0.3) });
  cols.forEach((x, i) => {
    const p = popS(cu.apps + i * 0.12); if (p <= 0) return;
    ctx.save(); ctx.translate(x, appY + 110); ctx.scale(p, p);
    paint(rrectPts(-95 + 7, -95 + 7, 190, 190, 26), { fill: C.ink, line: false, key: 'ash' + i });
    paint(rrectPts(-95, -95, 190, 190, 26), { fill: '#FFFFFF', key: 'app' + i, w: 4 });
    paint(ellipsePts(0, -10, 44, 44, 0, 30), { fill: C.greenL, key: 'dot' + i, w: 3, tex: [{ k: 'hatch', a: 0.8, gap: 6, al: 0.35 }] });
    ink([[-50, 52], [50, 52]], { w: 6, key: 'ln' + i });
    ctx.restore();
  });
  // the pipes: down from each app into one manifold, then into the box
  const top = appY + 215, man = 1010, boxY = 1080;
  cols.forEach((x, i) => {
    paint(rrectPts(x - 16, top, 32, man - top, 6), { fill: C.cream, key: 'pipe' + i, w: 4, tex: [{ k: 'hatch', a: 0.8, gap: 7, al: 0.3 }] });
  });
  if (ev(cu.pipes, 0.4) > 0) paint(rrectPts(cols[0] - 16, man - 16, cols[2] - cols[0] + 32, 32, 6), { fill: C.cream, key: 'man', w: 4, tex: [{ k: 'hatch', a: 0.8, gap: 7, al: 0.3 }] });
  ink([[470, man + 16], [470, boxY]], { w: 26, color: C.ink, key: 'feed', frac: ev(cu.pipes + 0.2, 0.3) });
  // the plumbing: Baseten under all of them
  if (TT > cu.pipes) {
    paint(rrectPts(90 + 8, boxY + 8, 760, 250, 14), { fill: C.ink, line: false, key: 'bsh' });
    paint(rrectPts(90, boxY, 760, 250, 14), { fill: C.paper, key: 'base', w: 5, tex: [{ k: 'cross', c: C.faded, al: 0.22, gap: 9 }] });
    capText('BASETEN', 470, boxY + 130, 86, C.ink, { align: 'center', frac: ev(cu.pipes + 0.1, 0.4) });
    capText('AI INFRASTRUCTURE', 470, boxY + 195, 34, C.green, { mono: true, weight: 700, align: 'center', frac: ev(cu.label - 0.4, 0.4) });
  }
  // what flows up the pipes to the products
  if (TT > cu.flow) for (let i = 0; i < 9; i++) {
    const x = cols[i % 3], ph = ((TT - cu.flow) * 0.9 + i / 9) % 1, y = man - ph * (man - top);
    ctx.fillStyle = C.green; ctx.beginPath(); ctx.arc(x, y, 11, 0, TAU); ctx.fill();
  }
  if (TT > cu.label) inkCard('the plumbing under AI', CX, 1430, 46, { rot: 0.012, frac: ev(cu.label, 0.5) });
}
