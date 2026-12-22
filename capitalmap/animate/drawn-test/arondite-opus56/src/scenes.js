// =====================================================================
//  SCENE - Arondite: the raise came just a week after the MoD announced the AI contract.
//  Told in the order Simon says it: the raise, the week before it, then the contract that started it.
//  Final picture reads top left to bottom right: contract, seven days, raise. Red belongs to the contract only.
// =====================================================================
const ROW_Y = 975, TILE_W = 110, TILE_H = 130, dayX = (i) => 125 + i * 125;

function scene() {
  const cu = TIMELINE.cues;
  paperSheet('pg', { ruled: false });
  // who reports it: a small masthead
  capText('SIFTED REPORTS', 70, 310, 44, C.faded, { mono: true, weight: 700, frac: ev(0.05, 0.45) });
  ink([[70, 338], [930, 338]], { w: 5, key: 'mast', amt: 1.2, frac: ev(0.1, 0.6) });
  // the week and the raise start mid-page, then move down to make room for what came before
  const lift = lerp(-300, 0, EZ.io(ev(cu.ministry - 0.58, 0.55)));
  ctx.save(); ctx.translate(0, lift);
  weekRow(cu);
  raisePile(cu);
  ctx.restore();
  ministry(cu);
  contractPaper(cu);
  arrowDown(125, 878, 956, C.red, cu.contract + 0.1, 'arC');
}

function arrowDown(x, y0, y1, color, t, key) {
  ink([[x, y0], [x, y1]], { w: 9, color, key: key + 's', amt: 1, frac: ev(t, 0.16) });
  ink([[x - 23, y1 - 25], [x, y1], [x + 23, y1 - 25]], { w: 9, color, key: key + 'h', amt: 1, frac: ev(t + 0.1, 0.12) });
}

// ---- seven calendar days, counted back from the raise
function weekRow(cu) {
  const cy = ROW_Y + TILE_H / 2;
  for (let i = 0; i < 7; i++) {
    const t = cu.week + 0.43 + (6 - i) * 0.045, p = popS(t), x = dayX(i);
    if (p < 1) planInk(rrectPts(x - TILE_W / 2, ROW_Y, TILE_W, TILE_H, 12), { closed: true, c: 'rgba(110,106,98,0.55)', w: 3.5, dash: [12, 11], amt: 1, key: 'slot' + i, frac: ev(0.15 + i * 0.09, 0.35) });
    if (p <= 0) continue;
    const first = i === 0 && TT >= cu.contract + 0.22;
    ctx.save(); ctx.translate(x, cy); ctx.scale(p, p);
    paint(rrectPts(-55 + 7, -65 + 7, TILE_W, TILE_H, 12), { fill: C.ink, line: false, key: 'dsh' + i, amt: 1 });
    paint(rrectPts(-55, -65, TILE_W, TILE_H, 12), { fill: '#FFFFFF', key: 'day' + i, w: 4, amt: 1 });
    paint(rrectPts(-55, -65, TILE_W, 38, 10), { fill: first ? C.red : C.ink, key: 'band' + i, w: 4, amt: 1 });
    for (const s of [-1, 1]) paint(rrectPts(s * 26 - 6, -78, 12, 30, 6), { fill: C.paper, key: 'ring' + i + s, w: 3, amt: 0.6 });
    const m = ev(t + 0.16, 0.2);
    ink([[-23, -5], [23, 41]], { w: 7, key: 'xa' + i, amt: 1.4, frac: clamp(m * 2) });
    ink([[23, -5], [-23, 41]], { w: 7, key: 'xb' + i, amt: 1.4, frac: clamp(m * 2 - 1) });
    ctx.restore();
  }
  capText('JUST', 74, 1272, 48, C.faded, { mono: true, weight: 700, frac: ev(cu.week, 0.2) });
  capText('A WEEK', 68, 1386, 106, C.ink, { frac: ev(cu.week + 0.3, 0.35) });
  arrowDown(875, 1122, 1222, C.ink, cu.week + 0.73, 'arR');
}

// ---- the raise: three growing stacks of coins
function coin(x, y, key, top) {
  const rx = 50, ry = 16, th = 26;
  const side = [...ellipsePts(x, y, rx, ry, 0, 16, 0, Math.PI), ...ellipsePts(x, y - th, rx, ry, 0, 16, Math.PI, TAU)];
  paint(side, { fill: C.cream, key: key + 's', w: 3.5, amt: 0.8, tex: [{ k: 'hatch', a: Math.PI / 2, gap: 9, al: 0.45, w: 1.8 }] });
  paint(ellipsePts(x, y - th, rx, ry, 0, 32), { fill: '#FFFFFF', key: key + 't', w: 3.5, amt: 0.8 });
  if (top) ink(ellipsePts(x, y - th, rx * 0.62, ry * 0.58, 0, 26), { closed: true, w: 2.5, key: key + 'r', amt: 0.5 });
}
function raisePile(cu) {
  if (TT < cu.raise) return;
  const base = 1420, xs = [645, 760, 875], counts = [2, 4, 6];
  ink([[580, base + 18], [932, base + 18]], { w: 6, key: 'ground', amt: 1, frac: ev(cu.raise, 0.25) });
  let n = 0;
  xs.forEach((x, s) => {
    for (let j = 0; j < counts[s]; j++, n++) {
      const k = ev(cu.raise + n * 0.035, 0.2); if (k <= 0) continue;
      coin(x, base - j * 26 - 110 * (1 - EZ.o3(k)), 'coin' + s + j, j === counts[s] - 1);
    }
  });
  capText('THE RAISE', 760, 1486, 46, C.ink, { mono: true, weight: 700, align: 'center', frac: ev(cu.raise + 0.2, 0.35) });
}

// ---- the ministry: a columned government building; its flag goes up on 'announced'
function flag(px, py, fw, fh) {
  const at = (u, v) => [px + u * fw, py + v * fh + Math.sin(u * 4.5 - TT * 5) * 7 * u];
  const run = (u0, v0, u1, v1) => { const P = []; for (let i = 0; i <= 10; i++) P.push(at(lerp(u0, u1, i / 10), lerp(v0, v1, i / 10))); return P; };
  paint([...run(0, 0, 1, 0), ...run(1, 0, 1, 1), ...run(1, 1, 0, 1), ...run(0, 1, 0, 0)], { fill: '#FFFFFF', key: 'flag', w: 4, amt: 0.6 });
  ink(run(0.03, 0.04, 0.97, 0.96), { w: 4, key: 'fd1', amt: 0.4 });
  ink(run(0.03, 0.96, 0.97, 0.04), { w: 4, key: 'fd2', amt: 0.4 });
  ink(run(0.5, 0.05, 0.5, 0.95), { w: 19, color: '#FFFFFF', key: 'fw1', amt: 0.3 });
  ink(run(0.05, 0.5, 0.95, 0.5), { w: 19, color: '#FFFFFF', key: 'fw2', amt: 0.3 });
  ink(run(0.5, 0.05, 0.5, 0.95), { w: 10, key: 'fc1', amt: 0.3 });
  ink(run(0.04, 0.5, 0.96, 0.5), { w: 10, key: 'fc2', amt: 0.3 });
}
function ministry(cu) {
  const p = popS(cu.ministry); if (p <= 0) return;
  const x = 725, g = 822;
  ctx.save(); ctx.translate(x, g); ctx.scale(p, p); ctx.translate(-x, -g);
  // pole and flag stand behind the roof
  ink([[x, 510], [x, 384]], { w: 7, key: 'pole', amt: 0.6 });
  if (TT >= cu.announced) flag(x + 4, lerp(500, 392, EZ.o3(ev(cu.announced, 0.4))), 126, 76);
  // wall, door, columns
  paint(rrectPts(552, 612, 346, 172, 2), { fill: C.cream, key: 'wall', w: 4, amt: 1, tex: [{ k: 'cross', c: C.faded, al: 0.4, gap: 9 }] });
  paint(rrectPts(x - 30, 668, 60, 116, 4), { fill: C.ink, key: 'door', w: 4, amt: 0.8 });
  [582, 652, 798, 868].forEach((cx, i) => {
    paint(rrectPts(cx - 17, 624, 34, 150, 3), { fill: '#FFFFFF', key: 'col' + i, w: 4, amt: 0.8, tex: [{ k: 'hatch', a: Math.PI / 2, gap: 9, al: 0.3 }] });
    paint(rrectPts(cx - 24, 612, 48, 14, 3), { fill: '#FFFFFF', key: 'cap' + i, w: 3.5, amt: 0.6 });
    paint(rrectPts(cx - 24, 770, 48, 14, 3), { fill: '#FFFFFF', key: 'foot' + i, w: 3.5, amt: 0.6 });
  });
  // roof
  paint([[522, 580], [x, 490], [928, 580]], { fill: '#FFFFFF', key: 'roof', w: 5, amt: 1, tex: [{ k: 'hatch', a: 0.8, gap: 10, al: 0.22 }] });
  paint(ellipsePts(x, 549, 17, 17, 0, 24), { fill: C.paper, key: 'boss', w: 4, amt: 0.6 });
  paint(rrectPts(534, 580, 382, 32, 3), { fill: '#FFFFFF', key: 'beam', w: 5, amt: 1 });
  // steps
  paint(rrectPts(527, 791, 408, 38, 3), { fill: C.ink, line: false, key: 'stsh', amt: 1 });
  paint(rrectPts(536, 782, 378, 20, 3), { fill: '#FFFFFF', key: 'st1', w: 4, amt: 0.8 });
  paint(rrectPts(520, 802, 408, 20, 3), { fill: '#FFFFFF', key: 'st2', w: 4, amt: 0.8 });
  ctx.restore();
  capText('UK MINISTRY', x, 872, 38, C.ink, { mono: true, weight: 700, align: 'center', frac: ev(cu.ministry + 0.1, 0.4) });
  capText('OF DEFENCE', x, 916, 38, C.ink, { mono: true, weight: 700, align: 'center', frac: ev(cu.ministry + 0.74, 0.4) });
}

// ---- the contract: leaves the ministry's door, gets the name, then the stamp
function contractPaper(cu) {
  const k = ev(cu.award, 0.5); if (k <= 0) return;
  const e = EZ.o3(k), hit = ev(cu.contract + 0.08, 0.2), knock = hit > 0 && hit < 1 ? Math.sin(hit * Math.PI) : 0;
  const x = lerp(725, 250, e), y = lerp(725, 625, e) - 60 * Math.sin(e * Math.PI), s = lerp(0.12, 1, e) * (1 - 0.03 * knock);
  const w = 340, h = 440, L = -w / 2, T = -h / 2, f = 48;
  const sheet = [[L, T], [L + w - f, T], [L + w, T + f], [L + w, T + h], [L, T + h]];
  ctx.save(); ctx.translate(x, y); ctx.rotate(lerp(0.3, -0.035, e) - 0.012 * knock); ctx.scale(s, s);
  paint(sheet.map(([a, b]) => [a + 7, b + 7]), { fill: C.ink, line: false, key: 'docsh', amt: 1 });
  paint(sheet, { fill: '#FFFFFF', key: 'doc', w: 5, amt: 1 });
  paint([[L + w - f, T], [L + w, T + f], [L + w - f, T + f]], { fill: C.cream, key: 'fold', w: 4, amt: 0.6, tex: [{ k: 'hatch', a: 0.8, gap: 7, al: 0.35 }] });
  // the name, on 'Arondite'
  capText('ARONDITE', -140, -112, 48, C.ink, { frac: ev(cu.award + 0.49, 0.3) });
  ink([[-140, -88], [140, -88]], { w: 5, key: 'nameln', amt: 1, frac: ev(cu.award + 0.55, 0.3) });
  // the small print
  [[-50, 140], [-20, 118], [10, 134]].forEach(([yy, x1], i) => ink([[-140, yy], [x1, yy]], { w: 5, color: C.faded, alpha: 0.5, key: 'pr' + i, amt: 1 }));
  // signature line
  ink([[-140, 182], [30, 182]], { w: 3.5, key: 'sigln', amt: 0.8 });
  const sig = []; for (let i = 0; i <= 26; i++) sig.push([-128 + i * 5.2, 164 + Math.sin(i * 1.15) * (15 - i * 0.4)]);
  ink(sig, { w: 4, key: 'sig', amt: 0.6, frac: ev(cu.award + 0.75, 0.35) });
  stamp('AI CONTRACT', 0, 84, 40, C.red, cu.contract, { rot: -0.09 });
  ctx.restore();
}
