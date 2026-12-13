"""The Checker: a second model reads a finished script against its sources before anyone voices it.

It is not the writer. It gets the script, the on-screen text and the source articles, and reports claims the sources
don't support, numbers that differ, advice, election endorsements, defamation risk, graphic description and meta lines.
config `checker.mode`: off (default, no call), report (issues go on the draft for the owner to read), block (a failing
script gets one rewrite with the Checker's notes, then is dropped).
"""
from typing import Literal

from pydantic import BaseModel, Field

SYSTEM = """You review a short news video script before it is voiced and posted. You did not write it. Read the script,
the on-screen text and the source articles, then report problems. Be strict about facts and calm about style. The script
may be in English or Spanish; quote it in its own language and write your notes in English.

Report an issue when:
- unsupported: a factual claim (a number, date, name, quote or event) appears in no source text.
- mismatch: a number, date or name differs from the sources.
- advice: the script tells viewers what to buy, sell, invest in or do with their money. Explaining an effect on prices,
  currency, rates, remittances or jobs is fine.
- endorsement: it takes a side for or against a party, candidate or government, or judges a public figure without
  attributing the judgment to someone in the sources.
- defamation: it states or implies wrongdoing by a named person or company that the sources don't report.
- graphic: it describes violence, injuries or deaths in graphic detail.
- meta: it talks about the sources, the writer or the video itself instead of the story.
Severity is "block" for unsupported, mismatch, advice, endorsement, defamation and graphic; "warn" for meta and anything
about style.

Then score 1 to 5:
- hook: the first sentence states the stake in plain words within its first five words, with at most one number.
- clarity: a viewer who missed the news can follow it.
- accuracy: overall faithfulness to the sources.

Return an empty issue list when there are none. Never invent problems to look thorough."""

BLOCKING = {"unsupported", "mismatch", "advice", "endorsement", "defamation", "graphic"}
MAX_SOURCE_CHARS = 20000  # per source: the facts sit early in an article, and this bounds the bill


class Issue(BaseModel):
    kind: Literal["unsupported", "mismatch", "advice", "endorsement", "defamation", "graphic", "meta", "other"]
    severity: Literal["block", "warn"]
    quote: str = Field(description="The exact words from the script or on-screen text")
    why: str = Field(description="One sentence: what is wrong, citing the source when it disagrees")
    fix: str = Field(description="A concrete rewrite, or 'cut it'")


class Check(BaseModel):
    issues: list[Issue]
    hook: int = Field(description="1 to 5")
    clarity: int = Field(description="1 to 5")
    accuracy: int = Field(description="1 to 5")


def settings(cfg: dict) -> dict:
    s = {"mode": "off", "min_score": 3, "effort": "medium", "model": None, **(cfg.get("checker") or {})}
    if s["mode"] is False:  # an unquoted `mode: off` in YAML
        s["mode"] = "off"
    if s["mode"] not in ("off", "report", "block"):
        s["mode"] = "off"
    return s


def _body(narration: str, on_screen: list[str], sources: list[dict]) -> str:
    out = ["SCRIPT (voiced):", narration.strip(), "", "ON SCREEN:"]
    out += [f"- {t}" for t in on_screen if t and t.strip()] or ["- (none)"]
    for i, s in enumerate(sources, 1):
        text = (s.get("text") or "").strip()
        if text:
            out += ["", f"SOURCE {i}: {s.get('name', '')} ({s.get('url', '')})", text[:MAX_SOURCE_CHARS]]
    return "\n".join(out)


def verdict(chk: dict, min_score: int = 3) -> str:
    """'fail' on any blocking issue or any score under min_score, else 'pass'."""
    if any(i["severity"] == "block" or i["kind"] in BLOCKING for i in chk.get("issues", [])):
        return "fail"
    if any(chk.get("scores", {}).get(k, 5) < min_score for k in ("hook", "clarity", "accuracy")):
        return "fail"
    return "pass"


def check(cfg: dict, narration: str, on_screen: list[str], sources: list[dict], log=print) -> dict | None:
    """The Checker's findings as a plain dict, or None when it is off or its reply can't be read (never blocks on that)."""
    s = settings(cfg)
    if s["mode"] == "off":
        return None
    from .write import _client
    try:
        msg = _client().messages.parse(
            model=s["model"],
            max_tokens=8000,
            output_config={"effort": s["effort"]},
            purpose="checker",
            system=SYSTEM,
            messages=[{"role": "user", "content": _body(narration, on_screen, sources)}],
            output_format=Check,
        )
    except Exception as e:  # a checker outage must not stop the day's drafts
        log(f"  checker unavailable ({type(e).__name__}); draft goes out unchecked")
        return None
    c = getattr(msg, "parsed_output", None)
    if getattr(msg, "stop_reason", "") == "refusal" or c is None:
        log("  checker gave no readable answer; draft goes out unchecked")
        return None
    clamp = lambda v: max(1, min(5, int(v)))  # noqa: E731
    out = {"issues": [i.model_dump() for i in c.issues],
           "scores": {"hook": clamp(c.hook), "clarity": clamp(c.clarity), "accuracy": clamp(c.accuracy)}}
    out["verdict"] = verdict(out, s["min_score"])
    return out


def rewrite_note(chk: dict) -> str:
    """The Checker's blocking findings as an instruction for one rewrite."""
    lines = [f"\"{i['quote']}\": {i['why']} Fix: {i['fix']}" for i in chk.get("issues", [])
             if i["severity"] == "block" or i["kind"] in BLOCKING]
    low = [k for k, v in chk.get("scores", {}).items() if v < 3]
    note = "An independent fact check of this script found: " + " | ".join(lines) if lines else ""
    if low:
        note += (" " if note else "") + "It also scored low on " + ", ".join(low) + "."
    return note


def markdown(chk: dict | None) -> list[str]:
    """Lines for the draft's 'Check before approving' list."""
    if not chk:
        return []
    sc = chk["scores"]
    lines = [f"- Checker: **{chk['verdict']}** (hook {sc['hook']}/5, clarity {sc['clarity']}/5, accuracy {sc['accuracy']}/5)"]
    lines += [f"  - {i['kind']} ({i['severity']}): \"{i['quote']}\". {i['why']} Fix: {i['fix']}" for i in chk["issues"]]
    return lines
