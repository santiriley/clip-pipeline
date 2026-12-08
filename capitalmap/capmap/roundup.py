"""The daily "Last 24 hours in venture" reel: every notable US/European round from the last day on one globe.

Drafted with the morning drafts, listed on the same GitHub issue as the last number, made by the same approve step.
Facts come from the articles themselves (fetched in full where open); every amount must be quoted from them.
"""
import json
import re
from datetime import datetime, timedelta, timezone
from pydantic import BaseModel, Field

from .fetch import LOCKED, article_text, load_inbox
from .geocode import Geocoder
from .write import META, STYLE, CityRef, _client

# The deal format's voice and accuracy rules, without its one-deal structure and example script.
VOICE = STYLE.split("Structure,")[0] + "Sound like" + STYLE.split("Sound like", 1)[1].split("The bar:")[0]
MIN_DEALS = 4
MAX_DEALS = 6


class RoundupDeal(BaseModel):
    inbox_id: str
    company: str
    what: str = Field(description="What the company does, under 8 words")
    city: CityRef
    amount_display: str = Field(description="e.g. '$40M', '€12M'")
    amount_usd_millions: float = Field(description="USD millions if the source gives USD, else 0")
    round: str = Field(description="e.g. 'Series B', 'Seed'")
    lead: str = Field(description="Lead investor, or empty if not stated")
    amount_evidence: str = Field(description="Exact quote from that deal's text stating the amount")
    narration: str = Field(description="What the narrator says over this deal: 20 to 32 words")


class RoundupDraft(BaseModel):
    usable: bool = Field(description=f"False if fewer than {MIN_DEALS} solid, distinct US/European rounds are in the list")
    skip_reason: str
    intro: str = Field(description="Opening line, under 22 words: the total or the striking pattern of the day")
    deals: list[RoundupDeal] = Field(description=f"{MIN_DEALS} to {MAX_DEALS} deals, biggest or most interesting first")
    outro: str = Field(description="Closing line, 18 to 30 words: the pattern across the day as a market thesis, ending in a question")
    title_note: str = Field(description="UPPERCASE kicker under 32 chars, e.g. '$1.2B ACROSS 6 ROUNDS'")


ROUNDUP_RULES = """
This is the daily "Last 24 hours in venture" reel: one globe, one pin per deal, about 65 seconds, 180 to 210 words in
total (intro + every deal line + outro). The narrator reads ~2.8 words a second.
- Only companies based in the US or Europe. No fund closes, acquisitions, layoffs or IPOs. One entry per company.
- Each deal line: who, what they do, how much, which round, who led, and one sharp detail. Plain words.
- The intro names the day's pattern or total, not "here are today's deals". The outro is a market thesis that ends in
  a question for the comments. Never a verdict on a company, round or price.
- Every amount must be quoted exactly from that deal's own text (amount_evidence). If a deal's text doesn't state it,
  leave the deal out.
"""


def window(cfg, hours=26) -> list[dict]:
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    max_tier = cfg.get("writer", {}).get("max_tier", 2)
    return [i for i in load_inbox(cfg) if not i.get("lead_from") and i.get("tier", 3) <= max_tier
            and datetime.fromisoformat(i["published"]) > since]


def paths(cfg, rid: str):
    d = cfg["work_dir"] / "roundups"
    d.mkdir(parents=True, exist_ok=True)
    return d / f"{rid}.json", d / f"{rid}.md"


def load(cfg, rid: str) -> dict:
    j, _ = paths(cfg, rid)
    if not j.exists():
        raise SystemExit(f"No roundup {rid}.")
    return json.loads(j.read_text())


def save(cfg, ep: dict, review: dict) -> None:
    j, md = paths(cfg, ep["id"])
    j.write_text(json.dumps({"episode": ep, "review": review}, indent=2))
    words = sum(len(s["narration"].split()) for s in ep["scenes"])
    lines = [f"# Last 24 hours in venture: {ep['date']}", "", f"Status: **{review['status']}** · {words} words", ""]
    for s in ep["scenes"]:
        lines.append(f"**{s['kind'].upper()}:** {s['narration']}  ")
    md.write_text("\n".join(lines) + "\n")


def draft(cfg, log=print) -> dict | None:
    pool = window(cfg)
    if len(pool) < MIN_DEALS:
        pool = window(cfg, 40)
    if len(pool) < MIN_DEALS:
        log(f"  roundup: only {len(pool)} stories in the window, no reel today")
        return None
    pool = sorted(pool, key=lambda i: (i.get("tier", 3), i["published"]))[:14]
    blocks = []
    for i in pool:
        text = "" if LOCKED.search(i["url"]) else article_text(cfg, i["url"], limit=3500)
        if text.startswith("[could not fetch"):
            text = ""
        blocks.append(f"ID {i['id']} | {i['source']} | {i['published'][:10]}\nHEADLINE: {i['title']}\n"
                      f"SUMMARY: {i['summary'][:600]}\nTEXT: {text}")
    msg = _client().messages.parse(
        model=cfg.get("writer", {}).get("model", "claude-opus-5-5"),
        max_tokens=12000,
        output_config={"effort": "high"},
        system=VOICE + "\n" + ROUNDUP_RULES,
        messages=[{"role": "user", "content": "Write today's roundup from these stories.\n\n" + "\n\n---\n\n".join(blocks)}],
        output_format=RoundupDraft,
    )
    d = msg.parsed_output
    if msg.stop_reason == "refusal" or not d or not d.usable:
        log(f"  roundup: skipped ({d.skip_reason if d else 'writer declined'})")
        return None
    by_id = {i["id"]: (i, b) for i, b in zip(pool, blocks)}
    geo = Geocoder(cfg)
    deals, seen = [], set()
    for x in d.deals[:MAX_DEALS]:
        src = by_id.get(x.inbox_id)
        quote = re.sub(r"\s+", " ", x.amount_evidence).strip().lower()
        if not src or not quote or quote not in re.sub(r"\s+", " ", src[1]).lower():
            log(f"  roundup: dropped {x.company} (amount not quoted from its own text)")
            continue
        if x.company.lower() in seen or META.search(x.narration):
            continue
        ll = geo(x.city.name, x.city.country)
        if not ll:
            log(f"  roundup: dropped {x.company} (can't place {x.city.name} on the map)")
            continue
        seen.add(x.company.lower())
        deals.append({"company": x.company, "what": x.what, "amount": x.amount_display, "amountValue": x.amount_usd_millions,
                      "round": x.round, "lead": x.lead, "source": src[0]["source"], "url": src[0]["url"],
                      "city": {"name": x.city.name, "lat": ll[0], "lon": ll[1]}, "narration": x.narration})
    if len(deals) < MIN_DEALS or META.search(d.intro + " " + d.outro):
        log(f"  roundup: only {len(deals)} deals survived the checks, no reel today")
        return None
    today = datetime.now()
    ep = {
        "id": f"{today:%Y-%m-%d}-roundup",
        "format": "roundup",
        "date": f"{today:%b} {today.day}, {today.year}",
        "kicker": d.title_note.upper()[:32],
        "deals": [{k: v for k, v in x.items() if k != "narration"} for x in deals],
        "scenes": [{"kind": "intro", "narration": d.intro}]
        + [{"kind": "deal", "deal": n, "narration": x["narration"]} for n, x in enumerate(deals)]
        + [{"kind": "outro", "narration": d.outro}],
    }
    save(cfg, ep, {"status": "draft", "amount_evidence": {x.company: x.amount_evidence for x in d.deals}})
    log(f"  roundup drafted: {len(deals)} deals")
    return ep


def caption(cfg, ep: dict) -> str:
    lines = [f"Last 24 hours in venture · {ep['date']}", ""]
    for x in ep["deals"]:
        lead = f", led by {x['lead']}" if x["lead"] else ""
        lines.append(f"{x['company']}: {x['amount']} {x['round']}{lead} ({x['source'].split(' (')[0]})")
    tags = " ".join(cfg["posting"].get("hashtags", []))
    return "\n".join(lines) + f"\n\n{ep['scenes'][-1]['narration']}\n\nNot investment advice. AI voice.\n\n{tags}"
