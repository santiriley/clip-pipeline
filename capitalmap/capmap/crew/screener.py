"""Story screener: a cheap Haiku pass between the picker and the writer.

On Dec 13 one of four failed writer calls was a roundup article the picker should have dropped, and it cost about $1.30.
The screener reads the headline and the start of the article and keeps only a single, named funding round that we have
not covered. It fails open: if it errors or declines, the story goes to the writer as before.
"""
from typing import Literal

from pydantic import BaseModel

MODEL, EFFORT = "claude-haiku-5-5", "low"
TEXT_CHARS = 2000

RULES = """You screen news articles for Capital Map, a short-video account that explains ONE startup funding round per
video. Keep the story only if the article is mainly about one named company raising one round (seed, Series A-F, growth,
or a strategic round with an amount). Drop it if it is:
- roundup: a list or digest of several deals (weekly funding roundups, "X startups raised", newsletters)
- repeat: the company is in the already-covered list
- not_funding: an acquisition, IPO, layoff, product launch, fund close by a VC firm, or opinion piece
- thin: no amount and no named lead investor anywhere in the text
Answer with keep, the kind, the company name as written, and one short reason."""


class Screen(BaseModel):
    keep: bool
    kind: Literal["single_round", "roundup", "repeat", "not_funding", "thin", "other"]
    company: str
    reason: str


def screen(messages, item: dict, text: str, covered: set[str]) -> Screen | None:
    """One Haiku call through write._client().messages. None means the screener could not decide; the caller keeps the story."""
    listing = ", ".join(sorted(covered)) or "none"
    try:
        msg = messages.parse(
            model=MODEL,
            max_tokens=1000,
            output_config={"effort": EFFORT},
            purpose="screener",
            system=RULES,
            messages=[{"role": "user", "content": (
                f"Already covered: {listing}\n\nHEADLINE: {item.get('title', '')}\nSOURCE: {item.get('source', '')}\n"
                f"ARTICLE START:\n{(text or item.get('summary', ''))[:TEXT_CHARS]}")}],
            output_format=Screen,
        )
    except Exception as e:
        print(f"  screener failed ({type(e).__name__}); keeping the story")
        return None
    if getattr(msg, "stop_reason", "") == "refusal" or not getattr(msg, "parsed_output", None):
        return None
    return msg.parsed_output
