// One render function for all three looks. The skin draws; this file decides
// what is on screen when. Every beat carries a diagram (map, term sheet,
// timeline, flow), per the Capital Map rule that every publish has diagrams.
import { DATA, S, BEATS, clamp, lerp, easeOut, easeInOut, back, prog, win, camera, project,
  countryPaths, applyCamera, arcPoints, strokeArc, drawWordCaption, dayX } from "./common.js";

const L = DATA.map.london, M = DATA.map.munich;

export function render(t, st, K) {
  const ctx = st.ctx;
  K.background(st, t);

  // 1. Contract card (0 to s1)
  const aC = win(t, 0, BEATS.week[1], .3, .35);
  if (aC) {
    const k = easeOut(prog(t, .05, .6));
    K.headline(st, "SERIES A · DEFENCE AI", "Contract first, cash a week later", aC, 300);
    K.card(st, 150, lerp(620, 560, k), 780, 470, aC * k, ctx => {
      K.label(st, "UK MINISTRY OF DEFENCE", 540, lerp(680, 620, k), 40, "ink", aC * k);
      K.lines(st, 230, lerp(740, 680, k), 620, 4, aC * k);
      K.label(st, "AI CONTRACT", 540, lerp(900, 840, k), 58, "ink", aC * k);
    });
    K.stamp(st, "AWARDED", 760, 980, -10, aC * back(prog(t, .9, .35)), "red");
    // second sentence: one week later, money arrives
    const kw = prog(t, S(1).start, .5);
    if (kw > 0) {
      K.weekStrip(st, 140, 1250, 800, 7 * easeOut(prog(t, S(1).start, 1.2)), aC * kw);
      K.bigNumber(st, "$30M", 540, 1450, 150, "green", aC * back(prog(t, S(1).start + 1.1, .4)));
    }
  }

  // 2. Map beats (s2 to s5)
  const aM = win(t, BEATS.map[0], BEATS.map[1], .45, .4);
  if (aM) {
    const cam = camera(t);
    ctx.save(); ctx.globalAlpha = aM;
    ctx.save(); applyCamera(ctx, cam);
    const hiUK = easeOut(prog(t, S(2).start + .6, .8));
    const hiDE = easeOut(prog(t, S(4).start + .6, .8));
    K.map(st, ctx, countryPaths(), cam, { "United Kingdom": hiUK, "Germany": hiDE });
    ctx.restore();
    // arc: capital flows Munich -> London
    const ka = easeInOut(prog(t, S(4).start + 1.6, 1.4));
    if (ka > 0) {
      const arc = arcPoints(project(cam, M), project(cam, L), .32);
      K.arc(st, ctx, arc, ka, aM);
    }
    ctx.restore();
    const pL = project(cam, L), pM = project(cam, M);
    K.pin(st, pL, "ARONDITE", "London · defence AI", aM * easeOut(prog(t, S(2).start + 1.1, .5)), "left");
    K.chip(st, "$30M SERIES A", pL[0], pL[1] + 120, aM * back(prog(t, S(3).start + .3, .4)), "green");
    K.pin(st, pM, "HV CAPITAL", "Munich · lead investor", aM * easeOut(prog(t, S(4).start + 1.2, .5)), "right");
    const kf = easeOut(prog(t, S(5).start, .5));
    if (kf > 0) K.banner(st, "German fund  →  British defence", 1330, aM * kf);
    K.headline(st, "THE DEAL", "Who wrote the check", aM, 300);
  }

  // 3. Term sheet (s6 to s8)
  const aT = win(t, BEATS.terms[0], BEATS.terms[1] + .2, .4, .35);
  if (aT) {
    K.headline(st, "THE TERMS", "What we can confirm", aT, 300);
    const rows = [
      ["Amount", "$30M", S(7).start + .1, "ink"],
      ["Round", "Series A", S(7).start + 1.2, "ink"],
      ["Lead", "HV Capital", S(7).start + 2.0, "ink"],
      ["Valuation", "Not given", S(8).start + .3, "faded"],
    ];
    K.card(st, 110, 480, 860, 820, aT * easeOut(prog(t, BEATS.terms[0], .5)), () => {});
    rows.forEach(([k, v, at, tone], i) => {
      const a = aT * easeOut(prog(t, at, .4));
      K.row(st, 170, 600 + i * 175, 740, k, v, a, tone);
    });
    if (t > S(8).start + .9) K.strike(st, 600, 600 + 3 * 175, 310, aT * easeOut(prog(t, S(8).start + .9, .4)));
  }

  // 4. One-week timeline (s9 to s10)
  const aW = win(t, BEATS.timeline[0], BEATS.timeline[1] + .1, .4, .35);
  if (aW) {
    K.headline(st, "THE TIMING", "Seven days", aW, 300);
    const s10 = S(10).start;
    const sweep = easeInOut(prog(t, s10 + 1.0, 4.4)) * 7;
    K.timeline(st, 560, aW, sweep);
    K.event(st, dayX(0), 560, "MoD contract", "announced", "red", "up", aW * back(prog(t, s10 + .6, .45)));
    K.event(st, dayX(7), 560, "$30M Series A", "led by HV Capital", "green", "down", aW * back(prog(t, s10 + 5.4, .45)));
    K.bigNumber(st, "7 DAYS", 540, 1130, 130, "ink", aW * easeOut(prog(t, s10 + 2.0, .6)));
    K.source(st, "Source: Sifted", 540, 1320, aW * easeOut(prog(t, s10 + .4, .5)));
  }

  // 5. Contracts, plural, product unknown (s11 to s12)
  const aP = win(t, BEATS.plural[0], BEATS.plural[1] + .1, .4, .3);
  if (aP) {
    K.headline(st, "WHAT WE KNOW", "Military contracts, plural", aP, 300);
    for (let i = 0; i < 3; i++) {
      const a = aP * back(prog(t, S(11).start + .3 + i * .45, .4));
      K.docIcon(st, 300 + i * 120, 720 - i * 30, a, i === 2 ? "red" : "ink");
    }
    const aq = aP * easeOut(prog(t, S(12).start, .5));
    K.row(st, 170, 1100, 740, "Product", "Not spelled out", aq, "faded");
  }

  // 6. The take (s13 to s15): contract replaces the pitch deck
  const aK = win(t, BEATS.take[0], BEATS.take[1] + .1, .4, .3);
  if (aK) {
    K.headline(st, "MY READ", "The contract is the pitch deck", aK, 300);
    const swap = easeInOut(prog(t, S(14).start + 1.2, .9));
    K.deckSwap(st, 540, 700, swap, aK);
    const kf = easeOut(prog(t, S(15).start, .6));
    K.flow(st, 1180, ["Win the customer", "Capital follows"], "≤ 1 week", aK * kf, easeInOut(prog(t, S(15).start + .6, 1.4)));
  }

  // 7. Who sets the pace (s16)
  const aR = win(t, BEATS.pace[0], BEATS.pace[1] + .1, .4, .3);
  if (aR) {
    K.headline(st, "WHO LEADS", "Sovereign buyers set the pace", aR, 300);
    const k = easeOut(prog(t, S(16).start + .3, 1.6));
    K.race(st, 640, ["Sovereign buyers", "Venture capital"], [k, k * .62], aR);
  }

  // 8. Question (s17)
  const aQ = win(t, BEATS.question[0], DATA.duration + 1, .4, .3);
  if (aQ) K.question(st, "Should defence founders chase the contract before the round?", aQ, t - BEATS.question[0]);

  drawWordCaption(st, t, K);
  K.overlay && K.overlay(st, t);
}
