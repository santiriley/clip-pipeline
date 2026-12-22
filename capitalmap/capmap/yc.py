"""Explaining this YC startup: one company from a Y Combinator batch of the last two years, explained on the map.

Daily by default (writer.yc.days), in posting.yc_slots (10:30 ET), as an extra draft on
the morning issue. Approved like any deal video. Candidates come from YC's public company directory (the same
yc-oss JSON the fund tracker reads); facts come only from the company's YC page, its own site and open news articles.
"""
import json
import re
from datetime import date, datetime

import requests
from pydantic import BaseModel, Field

from .config import user_agent
from .fetch import LOCKED, _domain, _english, article_text, news_search
from .notes import skipped
from .write import MIN_TEXT, STYLE, Draft, _client, _slug, assemble, covered, meta_lines

YC_URL = "https://yc-oss.github.io/api/companies/all.json"
YC_DEAL_URL = "https://www.ycombinator.com/deal"
SERIES = "EXPLAINING THIS YC STARTUP"
SEASON_MONTH = {"winter": 1, "spring": 4, "summer": 6, "fall": 9}
SHORT = {"winter": "W", "spring": "X", "summer": "S", "fall": "F"}
EUROPE = re.compile(
    r"\b(Europe|United Kingdom|UK|England|London|Germany|Berlin|Munich|France|Paris|Netherlands|Amsterdam|Spain|Madrid|"
    r"Barcelona|Portugal|Lisbon|Ireland|Dublin|Sweden|Stockholm|Denmark|Copenhagen|Norway|Oslo|Finland|Helsinki|"
    r"Switzerland|Zurich|Austria|Vienna|Italy|Milan|Belgium|Poland|Warsaw|Estonia|Czech|Prague)\b")
US = re.compile(r"\b(USA|United States|America / Canada)\b")

YC_RULES = """
This is "Explaining this YC startup", the daily episode on one company from a recent Y Combinator batch. Same voice,
length (130 to 150 words) and accuracy rules as the deal videos, but it explains a company, not a funding round:
- hook: the problem or the promise in words a non-investor feels, with Y Combinator named in the first sentence.
  e.g. "Y Combinator just backed a startup that does your taxes while you sleep." Never "today we're explaining".
- map: where the company is based, its YC batch, and only if the texts state them, any round raised since and who led.
  The video draws an arc from Y Combinator in San Francisco and from every other investor you list.
- deal: what the product does, step by step, in plain words, and who pays for it; one concrete customer, number or
  traction signal if the texts give one. No feature lists.
- take: the bigger market this company is a bet on, and why now; end with a yes/no question anyone can answer in one
  word ("Would you let an AI file your taxes?").
Never narrate Y Combinator's standard deal terms: they are the same for every company and waste seconds the
product needs. (If amount must fall back to the standard deal, use the YC DEAL PAGE total and quote it in
amount_evidence; it appears only on the deal card. Never "five hundred thousand dollars for seven percent".)
Fields: round = the batch in short form, e.g. "YC W25" (W winter, X spring, S summer, F fall). amount: the most
recent round the texts state; if none, Y Combinator's standard deal as the YC DEAL PAGE text states it, quoted in
amount_evidence and flagged in facts_to_check. investors: Y Combinator first (lead true, San Francisco, US), then
later investors the texts name. kicker e.g. "YC W25 · AI AGENTS". headline: what it does, under 40 characters.
Set usable to false if the texts don't explain the product well enough for 130 words of substance, or the company
looks shut down or pivoted away.
"""


class YCPick(BaseModel):
    slug: str
    appeal: int = Field(description="1-10: would someone who doesn't work in venture stop scrolling for this?")
    reason: str


class YCPicks(BaseModel):
    picks: list[YCPick]


def batch_start(batch: str) -> date | None:
    """'Winter 2025' or 'W25' -> the batch's first month."""
    b = (batch or "").strip().lower()
    m = re.match(r"(winter|spring|summer|fall)\s+(\d{4})", b)
    if m:
        return date(int(m[2]), SEASON_MONTH[m[1]], 1)
    m = re.match(r"([wxsf])(\d{2})$", b)
    if m:
        season = {"w": "winter", "x": "spring", "s": "summer", "f": "fall"}[m[1]]
        return date(2000 + int(m[2]), SEASON_MONTH[season], 1)
    return None


def short_batch(batch: str) -> str:
    m = re.match(r"(winter|spring|summer|fall)\s+(\d{4})", (batch or "").strip().lower())
    return f"YC {SHORT[m[1]]}{m[2][2:]}" if m else f"YC {batch}".strip()


def region(c: dict) -> str:
    where = " ".join([c.get("all_locations") or ""] + list(c.get("regions") or []))
    if US.search(where) or re.search(r",\s*[A-Z]{2},\s*USA", where):
        return "US"
    if EUROPE.search(where):
        return "EU"
    return ""


def within_months(batch: str, today: date, months: int) -> bool:
    start = batch_start(batch)
    if not start or start > today:
        return False
    age = (today.year - start.year) * 12 + today.month - start.month
    return age <= months


def excluded_as_repeat(c: dict, done: set[str], tried: set[str]) -> bool:
    """True when this company was already posted or already has a YC draft. A named preview opts out of this."""
    name = (c.get("name") or "").strip().lower()
    return bool(name) and (name in done or _slug(name) in tried)


def consider(c: dict, today: date, months: int, done: set[str], tried: set[str], skip_done: bool = True) -> bool:
    """The daily pool. Fall 2025 is inside a 24-month window on 2026-12-10. A hand-picked company ignores repeats."""
    if not within_months(c.get("batch") or "", today, months):
        return False
    if (c.get("status") or "Active").lower() != "active" or not c.get("website"):
        return False
    if not region(c):
        return False
    if skip_done and excluded_as_repeat(c, done, tried):
        return False
    return True


def candidates(cfg, months: int = 24, limit: int = 80, log=print, skip_done: bool = True) -> list[dict]:
    """Active US/European companies from batches that started in the last `months`, not covered yet, the most
    established first (YC's top-company flag, then team size), so the picker sees ones with a real story.
    skip_done=False keeps a company that was already drafted, which is how a named preview finds it."""
    r = requests.get(YC_URL, headers={"User-Agent": "Mozilla/5.0 " + user_agent(cfg)}, timeout=60)
    r.raise_for_status()
    today = date.today()
    done = covered(cfg)
    tried = {re.sub(r"^\d{4}-\d{2}-\d{2}-yc-", "", p.stem) for p in (cfg["work_dir"] / "drafts").glob("*-yc-*.json")}
    out = []
    for c in r.json():
        if not consider(c, today, months, done, tried, skip_done):
            continue
        out.append({**c, "region": region(c)})
    us = [c for c in out if c["region"] == "US"]
    log(f"  YC: {len(out)} active US/EU companies from the last {months} months ({len(us)} US)")
    out.sort(key=lambda c: (bool(c.get("top_company")), c.get("team_size") or 0), reverse=True)
    return out[:limit]


def pick(cfg, pool: list[dict], n: int = 3, log=print) -> list[tuple[dict, YCPick]]:
    listing = "\n".join(
        f"{c['slug']} | {c['name']} | {c.get('batch', '')} | {c['region']} | team {c.get('team_size') or '?'} | "
        f"{c.get('one_liner', '')} | {(c.get('long_description') or '')[:220]}" for c in pool)
    msg = _client().messages.parse(
        model=cfg.get("writer", {}).get("pick_model") or cfg.get("writer", {}).get("model", "claude-opus-5-6"),
        max_tokens=3000,
        output_config={"effort": "low"},
        system=STYLE,
        messages=[{"role": "user", "content": (
            f"Pick the {n} best companies for today's \"Explaining this YC startup\" video, best first "
            "(slug | name | batch | region | team size | one-liner | description). Rank for a mainstream audience: "
            "would someone who doesn't work in venture stop scrolling? Wins: a product people can picture or would "
            "use, a problem they feel (money, health, jobs, safety), AI doing a job people do, a bold or controversial "
            "idea, a company already known for something. Stalls: developer tools, infrastructure, niche B2B "
            "workflow software. US companies get a slight edge. Return slugs from the list.\n\n" + listing)}],
        output_format=YCPicks,
    )
    if msg.stop_reason == "refusal" or not msg.parsed_output:
        return []
    by_slug = {c["slug"]: c for c in pool}
    ranked = sorted([p for p in msg.parsed_output.picks if p.slug in by_slug], key=lambda p: -p.appeal)
    return [(by_slug[p.slug], p) for p in ranked][:n]


def _texts(cfg, c: dict, log=print) -> tuple[str, list[dict]]:
    """The company's YC page (primary), then its own site, YC's deal page and up to 3 open news articles naming it."""
    yc_page = c.get("url") or f"https://www.ycombinator.com/companies/{c['slug']}"
    primary = article_text(cfg, yc_page)
    if primary.startswith("[could not fetch"):
        primary = ""
    primary = "\n".join(x for x in [c.get("one_liner", ""), c.get("long_description", ""), primary] if x)
    extra = []
    site = article_text(cfg, c["website"])
    if len(site) >= 300 and not site.startswith("[could not fetch"):
        extra.append({"source": f"{c['name']} website", "url": c["website"], "text": site[:6000]})
    deal = article_text(cfg, YC_DEAL_URL, limit=3000)
    if not deal.startswith("[could not fetch"):
        extra.append({"source": "YC DEAL PAGE", "url": YC_DEAL_URL, "text": deal})
    seen = {_domain(yc_page), _domain(c["website"])}
    name = c["name"].strip()
    news = news_search(cfg, f'"{name}" Y Combinator') + news_search(cfg, f'"{name}" startup')
    found = 0
    for a in news:
        d = _domain(a["url"])
        if not d or d in seen or LOCKED.search(a["url"]) or d.endswith("msn.com"):
            continue
        seen.add(d)
        text = article_text(cfg, a["url"])
        if len(text) >= 800 and name.lower() in text.lower() and _english(text):
            extra.append({"source": d, "url": a["url"], "text": text[:8000]})
            found += 1
            if found >= 3:
                break
    log(f"    {name}: YC page {len(primary)} chars, {len(extra)} other text(s)")
    return primary, extra


def draft(cfg, log=print, company: str = "", notes: str = "") -> dict | None:
    """Today's YC explainer draft, or None. Never raises past the caller's guard for a bad directory answer."""
    y = cfg.get("writer", {}).get("yc", {})
    # A named company is a hand pick (the preview). It must still be found after that morning's draft.
    pool = candidates(cfg, months=y.get("months", 24), limit=100000 if company else 80, log=log,
                      skip_done=not bool(company))
    if company:  # a named company (tests, or a hand pick): skip the picker
        want = company.strip().lower()
        pool = [c for c in pool if want in (c.get("slug", "").lower(), c.get("name", "").strip().lower())]
        chosen = [(c, YCPick(slug=c["slug"], appeal=0, reason="picked by hand")) for c in pool[:1]]
    else:
        chosen = pick(cfg, pool, log=log)
    if not chosen:
        skipped("YC explainer: no candidates", log)
        return None
    for c, p in chosen:
        log(f"  YC writing: {c['name']} ({c.get('batch', '')}, appeal {p.appeal})")
        primary, extra = _texts(cfg, c, log)
        if len(primary) + sum(len(e["text"]) for e in extra) < MIN_TEXT or len(primary) < 200:
            skipped(f"YC {c['name']}: too little open text", log)
            continue
        others = "".join(f"\n\nALSO: {e['source']} ({e['url']}):\n{e['text']}" for e in extra)
        messages = [{"role": "user", "content": (
            f"Write today's \"Explaining this YC startup\" episode.\n\nCOMPANY: {c['name']} ({c['website']})\n"
            f"YC BATCH: {c.get('batch', '')} (short form {short_batch(c.get('batch', ''))})\n"
            f"LOCATION: {c.get('all_locations', '')}\n\nYC COMPANY PAGE:\n{primary}{others}\n\n"
            "Every fact must come from these texts. The YC company page is the on-screen source.")}]
        for _ in range(2):
            msg = _client().messages.parse(
                model=cfg.get("writer", {}).get("model", "claude-opus-5-6"),
                max_tokens=16000,
                output_config={"effort": "high"},
                script=True,  # the narration itself: high effort in production
                system=STYLE + "\n" + YC_RULES + (("\nNOTES FROM THE EDITOR (a person) for this story. Follow them "
                                                   "where the sources allow:\n" + notes.strip()) if notes.strip() else ""),
                messages=messages,
                output_format=Draft,
            )
            d = msg.parsed_output
            if msg.stop_reason == "refusal" or not d:
                break
            if not d.usable:
                skipped(f"YC {c['name']}: {d.skip_reason}", log)
                break
            bad = meta_lines(d)
            if bad:
                messages = messages + [{"role": "assistant", "content": d.model_dump_json()},
                                       {"role": "user", "content": "These lines talk about the source or sound "
                                        "machine-written: " + " | ".join(bad) + ". Rewrite without them."}]
                continue
            from .write import reviewed
            label = d.round
            directory = f"YC BATCH: {c.get('batch', '')}\nLOCATION: {c.get('all_locations', '')}"
            d = reviewed(cfg, d, [("YC directory", directory), ("Y Combinator", primary)] + [(e["source"], e["text"]) for e in extra], "", notes,
                         [], [], log)
            item = {"id": f"yc-{c['slug']}", "source": "Y Combinator",
                    "url": c.get("url") or f"https://www.ycombinator.com/companies/{c['slug']}",
                    "pick_reason": p.reason, "appeal": p.appeal}
            ep = assemble(cfg, item, d, log, extra={
                "id": f"{datetime.now():%Y-%m-%d}-yc-{_slug(c['name'])}", "format": "yc", "series": SERIES,
                # The batch, unless the reviewer relabelled the amount (a total raised is not YC's money).
                "deal": {"round": d.round if d.round.upper().startswith("YC") or d.round != label
                         else short_batch(c.get("batch", "")),
                         # Under $1M is YC's own standard deal, not news: the card shows the batch instead.
                         **({} if (d.amount_usd_millions or 0) >= 1 else {"amount": "", "amountValue": 0})}})
            if ep:
                log(f"  YC drafted: {c['name']}")
                return ep
            break
    skipped("YC explainer: no usable episode today", log)
    return None


def due(cfg, today: datetime | None = None) -> bool:
    days = cfg.get("writer", {}).get("yc", {}).get("days", ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
    return (today or datetime.now()).strftime("%a") in days
