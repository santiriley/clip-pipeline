// =====================================================================
//  SCENE — Arondite (Dec 7 Short): the UK Ministry of Defence contract on day one, the $30M Series A a week later.
//  Facts from the Short's script (Sifted): the raise came a week after the MoD awarded Arondite an AI contract.
// =====================================================================
function scene() {
  paperSheet('pg', { ruled: false });
  const cu = TIMELINE.cues;
  capText('ONE WEEK', 90, 420, 84, C.ink, { frac: ev(0.1, 0.35) });
  capText('from contract to cheque', 92, 480, 38, C.faded, { weight: 600, frac: ev(0.3, 0.4) });
  // eight days in two rows of four
  const x0 = 90, y0 = 600, s = 190, g = 18;
  for (let d = 0; d < 8; d++) {
    const x = x0 + (d % 4) * (s + g), y = y0 + Math.floor(d / 4) * (s + g);
    const k = ev(0.05 + d * 0.04, 0.3);
    if (k <= 0) continue;
    paint(rrectPts(x + 6, y + 6, s, s, 8), { fill: C.ink, line: false, key: 'dsh' + d });
    paint(rrectPts(x, y, s, s, 8), { fill: '#FFFFFF', key: 'day' + d, w: 3 });
    capText('DAY ' + (d + 1), x + 16, y + 40, 26, C.faded, { mono: true, weight: 700 });
    // the days between are crossed off one by one
    if (d >= 1 && d <= 6) {
      const t = cu.tick + (d - 1) * 0.26;
      ink([[x + 40, y + 70], [x + s - 40, y + s - 30]], { w: 7, color: C.ink, key: 'xa' + d, frac: ev(t, 0.1) });
      ink([[x + s - 40, y + 70], [x + 40, y + s - 30]], { w: 7, color: C.ink, key: 'xb' + d, frac: ev(t + 0.08, 0.1) });
    }
  }
  stamp('MoD CONTRACT', x0 + s * 0.55, y0 + s * 0.6, 30, C.red, cu.contract, { rot: -0.1 });
  stamp('$30M', x0 + 3 * (s + g) + s * 0.5, y0 + (s + g) + s * 0.58, 52, C.green, cu.money, { rot: -0.07 });
  // the line that ties them
  planInk([[x0 + s * 0.5, y0 + s + 2], [x0 + s * 0.5, y0 + s + g * 0.5], [x0 + 3 * (s + g) + s * 0.5, y0 + s + g * 0.5]], { key: 'tie', frac: ev(cu.tick, 1.7), c: 'rgba(200,16,46,0.9)' });
  if (TT > cu.money + 0.25) inkCard('Series A, a week later', CX, 1240, 46, { rot: 0.012, frac: ev(cu.money + 0.25, 0.5) });
}
