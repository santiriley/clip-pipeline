"""Researcher: a Sonnet pass that turns the day's sources into a fact pack before the writer runs.

The writer used to read three or four full articles and do the research and the writing in one Opus call. The
researcher does the reading at medium effort: every fact it lists carries the outlet it came from and the words that
support it, and it lists where the outlets disagree and what none of them says. The writer still gets the articles and
decides; the fact pack tells it where to look and what to leave out. It fails open: if it errors or declines, the
writer runs exactly as before.
"""
from pydantic import BaseModel, Field

MODEL, EFFORT = "claude-sonnet-5-5", "medium"
SOURCE_CHARS = 8000  # per article: the round's facts sit early, and this keeps the call near $0.04

RULES = """You are the researcher for Capital Map, a short-video account that explains one startup funding round per
video. A writer will script the video from your notes, so be exact and say where each fact comes from.

From the articles below, list:
- the round: company, round type, amount and currency, valuation if stated, date announced, lead and other investors.
- what the company does, in one plain sentence a viewer would understand.
- key facts a viewer would care about (customers, revenue or growth figures, founders' background, why this round,
  what the money is for), each with the outlet it came from and a short exact quote that supports it.
- conflicts: any figure, name or date where the outlets disagree, naming both versions.
- gaps: what a viewer would expect to hear that no article states (amount, lead investor, valuation, date).

Only report what an article states. Leave a field empty rather than guessing. Never add facts from your own knowledge."""


class Fact(BaseModel):
    claim: str
    source: str = Field(description="The outlet name as given in the SOURCE line")
    quote: str = Field(description="Short exact words from that article that support the claim")


class FactPack(BaseModel):
    company: str
    what_it_does: str
    round_type: str
    amount: str = Field(description="As written, with currency, or empty")
    valuation: str
    announced: str
    lead_investors: list[str]
    other_investors: list[str]
    key_facts: list[Fact]
    conflicts: list[str]
    gaps: list[str]


def _sources(item: dict, text: str, extra: list[dict]) -> str:
    out = [f"HEADLINE: {item.get('title', '')}", f"RSS SUMMARY: {item.get('summary', '')}"]
    for name, url, body in [(item.get("source", ""), item.get("url", ""), text)] + \
            [(e.get("source", ""), e.get("url", ""), e.get("text", "")) for e in extra]:
        if (body or "").strip():
            out += ["", f"SOURCE: {name} ({url})", body.strip()[:SOURCE_CHARS]]
    return "\n".join(out)


def research(messages, item: dict, text: str, extra: list[dict]) -> FactPack | None:
    """One Sonnet call through write._client().messages. None means no fact pack; the writer runs without one."""
    try:
        msg = messages.parse(
            model=MODEL,
            max_tokens=6000,
            output_config={"effort": EFFORT},
            purpose="researcher",
            system=RULES,
            messages=[{"role": "user", "content": _sources(item, text, extra)}],
            output_format=FactPack,
        )
    except Exception as e:
        print(f"  researcher failed ({type(e).__name__}); writing from the articles alone")
        return None
    if getattr(msg, "stop_reason", "") == "refusal" or not getattr(msg, "parsed_output", None):
        return None
    return msg.parsed_output


def notes(pack: FactPack | None) -> str:
    """The fact pack as a block for the writer's prompt, or '' when there is none."""
    if not pack:
        return ""
    lines = ["RESEARCH NOTES (a researcher read the articles above; every fact names its outlet). Use them to find "
             "facts fast, but the articles decide: never state a fact here that the articles don't support.",
             f"Company: {pack.company}. What it does: {pack.what_it_does}",
             f"Round: {pack.round_type or '?'}, {pack.amount or 'amount not stated'}"
             + (f", valuation {pack.valuation}" if pack.valuation else "")
             + (f", announced {pack.announced}" if pack.announced else ""),
             "Lead: " + (", ".join(pack.lead_investors) or "not stated")
             + ("; also: " + ", ".join(pack.other_investors) if pack.other_investors else "")]
    lines += [f"- {f.claim} ({f.source}: \"{f.quote}\")" for f in pack.key_facts]
    if pack.conflicts:
        lines.append("Outlets disagree on: " + " | ".join(pack.conflicts) + ". Use the primary source or leave it out.")
    if pack.gaps:
        lines.append("No article states: " + " | ".join(pack.gaps) + ". Don't fill these in.")
    return "\n".join(lines)
