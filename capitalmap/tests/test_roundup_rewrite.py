"""An older roundup draft gets its deal lines re-worded into the money-first order, and a bad rewrite is refused."""
from types import SimpleNamespace

from capmap import roundup


def _ep():
    deals = [{"company": "Rogo", "round": "Series E", "lead": "Bessemer", "what": "AI for finance work"},
             {"company": "Beebop", "round": "Series A", "lead": "Left Lane Capital", "what": "Grid batteries"},
             {"company": "ZaiNar", "round": "Series A2", "lead": "", "what": "Wi-Fi sensors"}]
    old = ["Rogo's AI does the finance work of Wall Street analysts. Four hundred million Series E, led by Bessemer.",
           "Beebop pools idle batteries into grid capacity. Twenty million Series A, led by Left Lane Capital.",
           "ZaiNar turns Wi-Fi into sensors. A hundred ninety million Series A2."]
    return {"deals": deals, "scenes": [{"kind": "intro", "narration": "x"}]
            + [{"kind": "deal", "deal": n, "narration": t} for n, t in enumerate(old)] + [{"kind": "outro", "narration": "y"}]}


def test_rewrite_keeps_facts(monkeypatch):
    new = [roundup._Line(deal=0, narration="Rogo. Four hundred million Series E, led by Bessemer. Its AI does the "
                         "finance work of Wall Street analysts."),
           roundup._Line(deal=1, narration="Beebop. Twenty million Series A, led by Sequoia. It pools idle batteries "
                         "into grid capacity."),  # invents a lead
           roundup._Line(deal=2, narration="ZaiNar. Two hundred ninety million Series A2. It turns Wi-Fi into sensors "
                         "for factories.")]  # changes the amount
    fake = SimpleNamespace(messages=SimpleNamespace(parse=lambda **k: SimpleNamespace(parsed_output=roundup._Lines(lines=new))))
    monkeypatch.setattr(roundup, "_client", lambda: fake)
    ep = _ep()
    olds = [s["narration"] for s in ep["scenes"]]
    out = roundup.rewrite_lines({}, ep, log=lambda *_: None)
    lines = [s["narration"] for s in out["scenes"]]
    assert lines[1].startswith("Rogo. Four hundred million")
    assert lines[2] == olds[2] and lines[3] == olds[3]
    assert out["lineOrder"] == roundup.LINE_ORDER


def test_explainer_must_be_a_full_sentence():
    # Santi, Dec 11: "AI for Wall Street." was too short for Rogo's page.
    assert not roundup.explainer_ok("Rogo. Four hundred million Series E. AI for Wall Street.")
    assert roundup.explainer_ok("Rogo. Four hundred million Series E. Its AI does the finance work of bank analysts.")
