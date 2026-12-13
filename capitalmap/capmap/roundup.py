"""The daily "Last 24 hours in venture" reel, the account's main post: 8-10 US/European rounds from the last day on
one globe, same cover and same time every day (the format that carries motionmedialabs' geopolitics account).

Drafted with the morning drafts, listed on the same GitHub issue as the last number, made by the same approve step.
Facts come from the articles themselves (fetched in full where open); every amount must be quoted from them.
"""
import json
import re
from datetime import datetime, timedelta, timezone
from pydantic import BaseModel, Field

from .fetch import LOCKED, article_text, load_inbox
from .geocode import Geocoder
from .notes import skipped
from .write import META, STYLE, CityRef, _client

# The deal format's voice and accuracy rules, without its one-deal structure and example script.
VOICE = STYLE.split("Structure,")[0] + "Sound like" + STYLE.split("Sound like", 1)[1].split("The bar:")[0]
MIN_DEALS = 5
TARGET_DEALS = 8
MAX_DEALS = 10
POOL = 26  # stories handed to the writer


class RoundupDeal(BaseModel):
    inbox_id: str
    company: str
    what: str = Field(description="What the company does, under 8 words")
    city: CityRef
    country_code: str = Field(description="ISO 3166 alpha-2 code of the company's country, e.g. 'US', 'GB', 'DE'")
    amount_display: str = Field(description="e.g. '$40M', '€12M'")
    amount_usd_millions: float = Field(description="USD millions if the source gives USD, else 0")
    round: str = Field(description="e.g. 'Series B', 'Seed'")
    lead: str = Field(description="Lead investor, or empty if not stated")
    amount_evidence: str = Field(description="Exact quote from that deal's text stating the amount")
    narration: str = Field(description="What the narrator says over this deal: 14 to 22 words, ending on what the "
                           "company does")


class RoundupDraft(BaseModel):
    usable: bool = Field(description=f"False if fewer than {MIN_DEALS} solid, distinct US/European rounds are in the list")
    skip_reason: str
    intro: str = Field(description="Opening line, under 18 words: the striking pattern or total of the day, as a hook")
    deals: list[RoundupDeal] = Field(description=f"{TARGET_DEALS} to {MAX_DEALS} deals when the list has them (at least "
                                     f"{MIN_DEALS}), the one a non-investor would care about most first")
    outro: str = Field(description="Closing line, 15 to 28 words: the pattern across the day as a market thesis, ending in a yes/no question")
    title_note: str = Field(description="UPPERCASE kicker under 32 chars, e.g. '$1.2B ACROSS 6 ROUNDS'")
    theme_title: str = Field(default="", description="Special episodes only: the theme as a 2-4 word UPPERCASE title, "
                             "e.g. 'THE AI BUBBLE', 'EUROPE'S DEFENSE RUSH'. Empty otherwise.")


ROUNDUP_RULES = """
This is the daily "Last 24 hours in venture" reel, the account's flagship: one globe, one pin per deal, 70 to 90
seconds, 200 to 250 words in total (intro + every deal line + outro). The narrator reads ~2.8 words a second.
Aim for 8 to 10 deals: the bundle is the point, every viewer should find one deal that hits them.
- Only companies based in the US or Europe. No fund closes, acquisitions, layoffs or IPOs. One entry per company.
- Order for a mainstream audience: defense, AI people use or worry about, consumer brands, famous investors and
  big jumps first; B2B infrastructure later.
- Geographic mix, leaning US: about 6 in 10 deals US-based when the list allows, never all European. Open on the
  biggest US deal unless a European one is clearly the bigger story.
- Each deal line, staccato, in this order (Santi, Dec 11: the map shows the company and the money, then a paper page
  explains what it does, then back to the map for the next company): who, how much, which round, who led, then what
  the company does in plain words as the line's last sentence: a full sentence with its own subject ("It ...",
  "Its AI ..."), 6 to 12 concrete words a drawing can show ("Its AI reads loan files and drafts the credit memo."),
  never a 3-word tag like "AI for Wall Street." A sharp detail goes before that last sentence if there's room. No
  filler between deals ("next up", "meanwhile").
- The narrator opens with the series name ("The last 24 hours in VC." / "The last 7 days in VC."); it is added
  for you, so the intro is the line right after it and never repeats it. The intro hooks with the day's total or its
  standout deal, not "here are today's deals". Name a single theme
  only if most of the deals really share it; never force one onto a mixed day. The outro is a market thesis that ends in
  a yes/no question anyone can answer in one word in the comments ("Is this an AI bubble?"). Never a verdict on a company, round or price.
- Every amount must be quoted exactly from that deal's own text (amount_evidence). If a deal's text doesn't state it,
  leave the deal out.
"""


WEEK_RULES = """
Today is the Sunday edition, "The last 7 days in venture": the week's 8 to 10 biggest or most talked-about US and
European rounds from the list below, not just today's. Same length and rules. The intro names the week's pattern.
"""

SPECIAL_RULES = """
Today is the weekly special: find the single strongest theme in this week's rounds that a non-investor cares about
(AI spending, defense, a country's breakout, robots, a famous investor's spree...) and build the episode around it.
Give it a 2-4 word UPPERCASE theme_title with stakes ("THE AI BUBBLE", "EUROPE'S DEFENSE RUSH", "THE ROBOT GOLD
RUSH"). Pick 5 to 8 rounds from the list that genuinely fit the theme, biggest first. The intro states the stakes, the
outro the thesis and a question. Every fact still comes from the deals' own texts. If no theme has 5 real rounds
behind it, set usable to false.
"""

MODES = {  # mode: (window hours, extra rules, on-screen title)
    "daily": (26, "", "THE LAST 24 HOURS IN VC"),
    "week": (7 * 24, WEEK_RULES, "THE LAST 7 DAYS IN VC"),
    "special": (7 * 24, SPECIAL_RULES, ""),
}


# Spoken over the big series title, word for word what's on screen (motionmedialabs: "The last 24 hours in geopolitics").
OPENER = {"daily": "The last 24 hours in VC. ", "week": "The last 7 days in VC. "}


def mode_for(day: datetime) -> str:
    """Sunday is the 7-day recap, Wednesday the themed special, every other day the 24-hour reel."""
    return {6: "week", 2: "special"}.get(day.weekday(), "daily")


def window(cfg, hours=26) -> list[dict]:
    """Funding stories from the last `hours`. Unlike the single-deal videos (tier 1-2 only, a full open article each),
    the roundup also takes tier 3 outlets and press wires, because each deal is one line whose amount must still be
    quoted from its own text."""
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    return [i for i in load_inbox(cfg) if not i.get("lead_from") and i.get("tier", 3) <= 3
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
    lines = [f"# {nice(ep.get('title') or 'The last 24 hours in VC')}: {ep['date']}", "", f"Status: **{review['status']}** · {words} words", ""]
    for s in ep["scenes"]:
        lines.append(f"**{s['kind'].upper()}:** {s['narration']}  ")
    md.write_text("\n".join(lines) + "\n")


def draft(cfg, log=print, mode: str | None = None) -> dict | None:
    """Today's episode; a Sunday recap or Wednesday special that can't be built falls back to the 24-hour reel."""
    mode = mode or mode_for(datetime.now())
    ep = _draft(cfg, log, mode)
    if ep is None and mode != "daily":
        log(f"  roundup: no {mode} episode, falling back to the 24-hour reel")
        ep = _draft(cfg, log, "daily")
    return ep


def _draft(cfg, log, mode: str) -> dict | None:
    hours, extra, title = MODES[mode]
    pool = window(cfg, hours)
    if mode == "daily" and len(pool) < TARGET_DEALS * 2:
        pool = window(cfg, 40)
    if mode != "daily":  # a week of stories: the better outlets first
        pool = [i for i in pool if i.get("tier", 3) <= 2] or pool
    if len(pool) < MIN_DEALS:
        skipped(f"roundup: only {len(pool)} stories in the window, no reel today", log)
        return None
    skip = set()
    if mode == "daily":  # companies getting their own video today stay out of today's reel
        for f in (cfg["work_dir"] / "drafts").glob(f"{datetime.now():%Y-%m-%d}-*.json"):
            try:
                skip.add(json.loads(f.read_text())["episode"]["company"]["name"].strip().lower())
            except (KeyError, ValueError):
                pass
    size = POOL if mode == "daily" else 40
    pool = sorted(pool, key=lambda i: (i.get("tier", 3), -datetime.fromisoformat(i["published"]).timestamp()))[:size]
    blocks = []
    for i in pool:
        text = "" if LOCKED.search(i["url"]) else article_text(cfg, i["url"], limit=2400 if mode == "daily" else 1500)
        if text.startswith("[could not fetch"):
            text = ""
        blocks.append(f"ID {i['id']} | {i['source']} | {i['published'][:10]}\nHEADLINE: {i['title']}\n"
                      f"SUMMARY: {i['summary'][:600]}\nTEXT: {text}")
    msg = _client().messages.parse(
        model=cfg.get("writer", {}).get("model", "claude-opus-5-5"),
        max_tokens=12000,
        output_config={"effort": "high"},
        script=True,  # the narration itself: high effort in production
        system=VOICE + "\n" + ROUNDUP_RULES + extra,
        messages=[{"role": "user", "content": "Write today's episode from these stories.\n\n"
                   + (f"Leave out these companies, they get their own video today: {', '.join(sorted(skip))}.\n\n" if skip else "") + "\n\n---\n\n".join(blocks)}],
        output_format=RoundupDraft,
    )
    d = msg.parsed_output
    if msg.stop_reason == "refusal" or not d or not d.usable:
        skipped(f"roundup: {d.skip_reason if d else 'writer declined'}", log)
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
        if x.company.lower() in seen or x.company.strip().lower() in skip or META.search(x.narration):
            continue
        ll = geo(x.city.name, x.city.country)
        if not ll:
            log(f"  roundup: dropped {x.company} (can't place {x.city.name} on the map)")
            continue
        seen.add(x.company.lower())
        deals.append({"company": x.company, "what": x.what, "amount": x.amount_display, "amountValue": x.amount_usd_millions,
                      "round": x.round, "lead": x.lead, "source": src[0]["source"], "url": src[0]["url"],
                      "country": x.country_code.upper()[:2],
                      "city": {"name": x.city.name, "lat": ll[0], "lon": ll[1]}, "narration": x.narration})
    if mode == "special" and not d.theme_title.strip():
        skipped("roundup: special has no theme title, no reel today", log)
        return None
    if len(deals) < MIN_DEALS or META.search(d.intro + " " + d.outro):
        skipped(f"roundup: only {len(deals)} deals survived the checks, no reel today", log)
        return None
    today = datetime.now()
    ep = {
        "id": f"{today:%Y-%m-%d}-roundup",
        "format": "roundup",
        "date": f"{today:%b} {today.day}, {today.year}",
        "kicker": d.title_note.upper()[:32],
        "mode": mode,
        "title": title or d.theme_title.strip().upper()[:32],
        "lineOrder": LINE_ORDER,
        "deals": [{k: v for k, v in x.items() if k != "narration"} for x in deals],
        "scenes": [{"kind": "intro", "narration": OPENER.get(mode, "") + d.intro}]
        + [{"kind": "deal", "deal": n, "narration": x["narration"]} for n, x in enumerate(deals)]
        + [{"kind": "outro", "narration": d.outro}],
    }
    save(cfg, ep, {"status": "draft", "amount_evidence": {x.company: x.amount_evidence for x in d.deals}})
    log(f"  roundup ({mode}) drafted: {len(deals)} deals")
    return ep


LINE_ORDER = "money-first"  # deal lines: who, how much, round, lead, then what the company does (Dec 11)


class _Line(BaseModel):
    deal: int
    narration: str


class _Lines(BaseModel):
    lines: list[_Line]


def _caps(text: str) -> set[str]:
    """Capitalised words that don't open a sentence: names, the facts a rewrite must not invent."""
    out = set()
    for sent in re.split(r"(?<=[.!?])\s+", text):
        for w in re.findall(r"[A-Za-z][\w'’-]*", sent)[1:]:
            if w[0].isupper():
                out.add(w.strip("'’").lower())
    return out


NUMS = re.compile(r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|"
                  r"sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|"
                  r"hundred|thousand|million|billion|point|half|\d[\d.,]*)\b", re.I)


def explainer_ok(line: str) -> bool:
    """The deal line's last sentence says what the company does: 6 to 14 words, so its paper page has time to read."""
    last = [x for x in re.split(r"(?<=[.!?])\s+", line.strip()) if x][-1:] or [""]
    return 6 <= len(last[0].split()) <= 14


def rewrite_lines(cfg, ep: dict, log=print) -> dict:
    """Re-word the deal lines of a draft written before LINE_ORDER into that order, same facts, no new ones.
    One writer call. A line that loses the company, adds a name, changes
    a number or falls outside 10 to 26 words keeps its old wording."""
    scenes = [s for s in ep["scenes"] if s["kind"] == "deal"]
    if not scenes:
        return ep
    listing = "\n".join(f"{s['deal']}: {s['narration']}" for s in scenes)
    try:
        msg = _client().messages.parse(
            model=cfg.get("writer", {}).get("model", "claude-opus-5-5"),
            max_tokens=3000,
            script=True,  # rewrites narration lines: high effort in production
            system=VOICE + "\n" + ROUNDUP_RULES,
            messages=[{"role": "user", "content": "These deal lines were written in an older order. Rewrite each one into "
                       "the deal-line order above (who, how much, which round, who led, then what the company does as the "
                       "last sentence, a full sentence of 6 to 12 words starting with It or Its). Keep every fact and figure exactly as written and add none: no new names, numbers or "
                       "claims. Same length, 14 to 22 words.\n\n" + listing}],
            output_format=_Lines,
        )
    except Exception as e:  # the old wording still renders; only the page timing is weaker
        log(f"  roundup: kept the old deal lines ({type(e).__name__}: {str(e)[:120]})")
        return ep
    new = {x.deal: x.narration.strip() for x in (msg.parsed_output.lines if msg.parsed_output else [])}
    for s in scenes:
        old, line = s["narration"], new.get(s["deal"], "")
        company = ep["deals"][s["deal"]]["company"]
        known = _caps(old) | {w.lower() for f in ("company", "round", "lead", "what") for w in
                              re.findall(r"[\w'’-]+", str(ep["deals"][s["deal"]].get(f, "")))}
        added = _caps(line) - known
        if (not line or company.lower() not in line.lower() or not 10 <= len(line.split()) <= 26
                or META.search(line) or added or not explainer_ok(line)
                or sorted(n.lower() for n in NUMS.findall(line)) != sorted(n.lower() for n in NUMS.findall(old))):
            log(f"  roundup: kept the old line for {company}" + (f" (new names: {', '.join(sorted(added))})" if added else ""))
            continue
        s["narration"] = line
    ep["lineOrder"] = LINE_ORDER
    return ep


def refresh(ep: dict) -> dict:
    """Bring a draft written under an older format up to date: the series title and its spoken opener."""
    mode = ep.get("mode", "daily")
    if mode in OPENER:
        ep["title"] = MODES[mode][2]
        intro = ep["scenes"][0]
        if intro["kind"] == "intro" and not intro["narration"].lower().startswith(OPENER[mode].strip().lower()[:-1]):
            intro["narration"] = OPENER[mode] + intro["narration"]
    return ep


def nice(title: str) -> str:
    """'EUROPE'S DEFENSE RUSH' -> "Europe's Defense Rush" (str.title() would give "Europe'S")."""
    keep = {"AI", "US", "UK", "EU", "VC", "VCS", "IPO", "USA"}
    return " ".join(w if w.strip("'’s") in keep or w in keep else w.capitalize() for w in title.split())


def flag(code: str) -> str:
    code = (code or "").upper()
    if code == "UK":
        code = "GB"
    return "".join(chr(0x1F1E6 + ord(c) - 65) for c in code) if len(code) == 2 and code.isalpha() else "🌍"


def caption(cfg, ep: dict) -> str:
    """motionmedialabs-style: what the format is, one flag bullet per deal, the closing question. No hashtags."""
    secs = round(sum(len(s["narration"].split()) for s in ep["scenes"]) / 2.8 / 10) * 10
    mode = ep.get("mode", "daily")
    head = {"daily": "Breaking down the last 24 hours in VC", "week": "Breaking down the last 7 days in VC"}.get(
        mode, f"{nice(ep.get('title', ''))}: the rounds behind it")
    lines = [f"{head} in {secs} seconds 🌍", ""]
    for x in ep["deals"]:
        lead = f", led by {x['lead']}" if x["lead"] else ""
        rnd = "" if re.fullmatch(r"(undisclosed|funding|funding round|round|venture round)?", x["round"].strip().lower()) else f" {x['round']}"
        lines.append(f"{flag(x.get('country', ''))} {x['company']} ({x['what']}) raised {x['amount']}{rnd}{lead}")
    outro = ep["scenes"][-1]["narration"]
    q = re.findall(r"[^.!?]*\?", outro)
    sources = sorted({x["source"].split(" (")[0] for x in ep["deals"]})
    return ("\n".join(lines) + (f"\n\n{q[-1].strip()}" if q else "")
            + f"\n\nSources: {', '.join(sources)}. Not investment advice. AI voice.")
