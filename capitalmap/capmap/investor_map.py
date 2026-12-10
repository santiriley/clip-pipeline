"""Who writes the first checks in a sector.

One globe video, a few times a week: 3 to 5 firms that led or joined a seed, pre-seed, or Series A in the
sector, each with 1 or 2 deals taken from text this pipeline fetched (RSS items and the article bodies it
downloads). Headquarters come only from `headquarters` in funds.yaml, each with a source_url. Fewer than 3
firms with a sourced deal and a verified city, and the video is skipped.

The script is filled from those facts. It does not judge a company, a round, or a price. Postiz gets the
same approve path as the other daily videos, and the ledger / stats tag is format=investor-map.
"""
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml

from .geocode import HUBS, _key

HERE = Path(__file__).resolve().parent.parent  # capitalmap/
FORMAT = "investor-map"
SERIES = "WHO WRITES THE FIRST CHECKS"
SAVE_LINE = "Save this before you raise."
MARKER = "Who writes the first checks"
DEFAULT_DAYS = ["Tue", "Thu", "Sat"]
MIN_FIRMS = 3
MAX_FIRMS = 5
DEALS_PER_FIRM = 2
LOOKBACK_DAYS = 45
MAX_VIDEOS_PER_DAY = 4

# More specific sectors first. A deal can match more than one; the video uses the sector with the most firms.
DEFAULT_SECTORS = [
    {"id": "robotics", "name": "robotics", "tag": "robotics",
     "keywords": [r"\brobot(?:ic|ics)?\b", r"\bhumanoid\b"]},
    {"id": "defense", "name": "defense", "tag": "defense",
     "keywords": [r"\bdefen[cs]e\b", r"\bmilitary\b", r"\bweapons?\b"]},
    {"id": "climate", "name": "climate", "tag": "climate",
     "keywords": [r"\bclimate\b", r"\bclean energy\b", r"\benergy grid\b", r"\bcarbon\b"]},
    {"id": "fintech", "name": "fintech", "tag": "fintech",
     "keywords": [r"\bfintech\b", r"\bfinancial institutions\b", r"\bpayments?\b"]},
    {"id": "biotech", "name": "biotech", "tag": "biotech",
     "keywords": [r"\bbiotech\b", r"\btherapeutic\b", r"\bdrug discovery\b"]},
    {"id": "healthcare", "name": "healthcare", "tag": "healthcare",
     "keywords": [r"\bhealthcare\b", r"\bmedtech\b", r"\bsurgical\b"]},
    {"id": "cybersecurity", "name": "cybersecurity", "tag": "cybersecurity",
     "keywords": [r"\bcybersecurity\b", r"\bcyber security\b"]},
    {"id": "ai", "name": "AI", "tag": "ai",
     "keywords": [r"\bAI\b", r"artificial intelligence", r"\bmachine learning\b"]},
]

JUDGMENT = re.compile(
    r"\b(buy|sell|overvalued|undervalued|smart bet|good investment|bad investment|you should invest|"
    r"great investment|poor investment)\b",
    re.I,
)
EARLY = re.compile(r"\b(pre-seed|preseed|seed|series\s+a)\b", re.I)
LATE = re.compile(r"\b(series\s+[b-z]|growth round|late[- ]stage)\b", re.I)
HEADER = re.compile(
    r"[A-Z][A-Za-z0-9&'.]+(?:\s+[A-Z][A-Za-z0-9&'.]+){0,3}\s+[–—-]\s+\$\d"
)
RAISE = re.compile(
    r".{0,500}?\b(?:has raised|today announced|announced|raised|lands|landed|secures|secured)\b.{0,350}?\.",
    re.I | re.S,
)
AMOUNT = re.compile(
    r"(?P<cur>\$|€|£)\s?(?P<num>\d+(?:\.\d+)?)\s?(?P<unit>million|billion|m|bn|b)\b",
    re.I,
)
FUND_CLOSE = re.compile(r"\b(?:raises|raised|closes|closed|lands)\b.{0,40}\b(?:new )?fund\b", re.I)
BODY_HINT = re.compile(r"pre-seed|preseed|\bseed\b|series\s+a|funding report|notable startup funding", re.I)

_ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
         "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
_TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]


def settings(cfg) -> dict:
    """Cadence and caps. Missing keys keep the defaults, and the format stays on unless enabled is set false."""
    w = ((cfg or {}).get("writer") or {}).get("investor_map") or {}
    posting = (cfg or {}).get("posting") or {}
    days = w.get("days")
    if days is None:
        days = list(DEFAULT_DAYS)
    return {
        "enabled": w.get("enabled", True),
        "days": list(days),
        "lookback_days": int(w.get("lookback_days", LOOKBACK_DAYS)),
        "min_firms": int(w.get("min_firms", MIN_FIRMS)),
        "max_firms": int(w.get("max_firms", MAX_FIRMS)),
        "deals_per_firm": int(w.get("deals_per_firm", DEALS_PER_FIRM)),
        "sectors": w.get("sectors") or DEFAULT_SECTORS,
        "max_videos_per_day": _video_cap(posting),
    }


def _video_cap(posting: dict) -> int | None:
    """Owner cap on videos per day. Absent means 4. 0 or below turns the cap off."""
    cap = posting.get("max_videos_per_day", MAX_VIDEOS_PER_DAY)
    if cap is None:
        cap = MAX_VIDEOS_PER_DAY
    cap = int(cap)
    return cap if cap > 0 else None


def _investor_day_cap(posting: dict) -> int | None:
    """Higher cap used only on investor-map weekdays. Absent, 0, or below means no raise."""
    raw = (posting or {}).get("max_videos_per_day_investor_map_days")
    if raw is None or raw == "":
        return None
    raw = int(raw)
    return raw if raw > 0 else None


def video_cap_for(posting: dict, day: date) -> int | None:
    """Videos allowed on `day`. Tue/Thu/Sat (or investor_map_cap_days) use the raised cap when it is set."""
    posting = posting or {}
    base = _video_cap(posting)
    higher = _investor_day_cap(posting)
    if base is None:
        return None
    days = posting.get("investor_map_cap_days")
    if days is None:
        days = DEFAULT_DAYS
    if higher and day.strftime("%a") in set(days):
        return higher
    return base


def due(cfg, today: date | None = None) -> bool:
    """True on the configured weekdays (Tue/Thu/Sat by default) when the format is enabled."""
    s = settings(cfg)
    if not s["enabled"] or not s["days"]:
        return False
    today = today or date.today()
    return today.strftime("%a") in set(s["days"])


def _kind_cap(posting: dict, kind: str) -> int | None:
    """Per-kind daily cap. Deals use deals_per_day. Money Map defaults to one a day. 0 or below means no kind cap."""
    if kind == "deal":
        raw = (posting or {}).get("deals_per_day")
    elif kind == "money_map":
        raw = (posting or {}).get("money_map_per_day", 1)
    else:
        return None
    if raw is None or raw == "":
        return None
    raw = int(raw)
    return raw if raw > 0 else None


def slot_budget(posting: dict, kind: str, kind_counts: dict, all_counts: dict):
    """(per_day, day_counts) for next_slot.

    A day is full when this kind's own cap is hit (deals_per_day, or one Money Map) or the day already has
    its video cap. The usual cap is max_videos_per_day (4). On investor-map weekdays the cap is
    max_videos_per_day_investor_map_days (5) when that key is set. Other days stay at 4. The returned count
    marks a day that has hit this kind's own cap as already full, so the slot finder skips it.
    per_day is an int, or a date -> int callable when the weekday cap differs.
    """
    posting = posting or {}
    cap = _video_cap(posting)
    higher = _investor_day_cap(posting)
    kind_cap = _kind_cap(posting, kind)
    if cap is None and kind_cap is None:
        return None, {}
    # A raised cap with the base cap turned off does not turn the cap back on.
    use_days = higher is not None and cap is not None and higher != cap

    def cap_for(d: date) -> int | None:
        return video_cap_for(posting, d)

    per = cap_for if use_days else (cap if cap is not None else kind_cap)
    counts = dict(all_counts if cap is not None else kind_counts)
    if kind_cap is not None and per is not None:
        for d, n in kind_counts.items():
            if n >= kind_cap:
                limit = per(d) if callable(per) else per
                if limit is not None:
                    counts[d] = max(counts.get(d, 0), limit)
    return per, counts


def load_headquarters(path: Path | None = None) -> list[dict]:
    """Verified firm cities. An entry without a source_url or a known city is dropped, not guessed."""
    p = path or HERE / "funds.yaml"
    raw = yaml.safe_load(p.read_text()) or {}
    out = []
    for e in raw.get("headquarters") or []:
        name = (e.get("name") or "").strip()
        city = (e.get("city") or "").strip()
        url = (e.get("source_url") or "").strip()
        if not name or not city or not url:
            continue
        loc = city_point(city, e.get("country") or "")
        if not loc:
            continue
        aliases = []
        for a in [name, *(e.get("aliases") or [])]:
            a = str(a).strip()
            if a and a.lower() not in {x.lower() for x in aliases}:
                aliases.append(a)
        out.append({
            "name": name,
            "aliases": aliases,
            "city": loc["name"],
            "lat": loc["lat"],
            "lon": loc["lon"],
            "country": e.get("country") or "",
            "source_url": url,
            "source_quote": (e.get("source_quote") or "").strip(),
            "basis": e.get("basis") or "",
            "site": (e.get("site") or "").strip(),
        })
    return out


def city_point(name: str, country: str = "") -> dict | None:
    """Coordinates from the bundled hub table only. Never from a model and never from a live geocoder."""
    for k in _key(name, country):
        if k in HUBS:
            lat, lon = HUBS[k]
            return {"name": name, "lat": lat, "lon": lon}
    return None


def _norm_space(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def _chunks(text: str) -> list[str]:
    """A funding-roundup page is one blurb per company. A single-deal article stays one chunk."""
    text = _norm_space(text)
    starts = [m.start() for m in HEADER.finditer(text)]
    if len(starts) < 2:
        return [text] if text else []
    out = []
    for i, s in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else len(text)
        out.append(text[s:end])
    return out


def _focus_raise(sent: str) -> str:
    """The clause around the raise verb. Drops the roundup banner and the later 'total funding' list."""
    verbs = list(re.finditer(r"\b(?:has raised|today announced|announced|raised|lands|landed|secures|secured)\b", sent, re.I))
    verbs = [v for v in verbs if not re.search(r"has now raised", sent[max(0, v.start() - 8):v.end() + 1], re.I)]
    if not verbs:
        return ""
    window = sent[max(0, verbs[-1].start() - 180):]
    window = re.split(r"\b(?:Founded by|has now raised a total)\b", window, maxsplit=1, flags=re.I)[0]
    return _norm_space(window)


def _round_sentences(chunk: str) -> list[str]:
    """Every seed / pre-seed / Series A clause in a chunk. A roundup page has several."""
    out = []
    seen = set()
    for m in RAISE.finditer(chunk):
        sent = _focus_raise(_norm_space(m.group(0)))
        if not sent or sent in seen:
            continue
        if not EARLY.search(sent) or LATE.search(sent):
            continue
        if re.search(r"seed, pre-seed, and angel", sent, re.I):
            continue
        seen.add(sent)
        out.append(sent)
    return out


def _norm_round(sentence: str) -> str:
    low = sentence.lower()
    if re.search(r"series\s+a", low):
        return "Series A"
    has_pre = "pre-seed" in low or "preseed" in low
    has_seed = re.search(r"\bseed\b", low) and not has_pre or (has_pre and re.search(r"(?<!pre-)(?<!pre)\bseed\b", low))
    # "pre-seed and seed" names both. A bare "seed" does not.
    both = has_pre and re.search(r"(?<!pre-)\bseed\b", low.replace("pre-seed", " ").replace("preseed", " "))
    if has_pre and both:
        return "Pre-seed and seed"
    if has_pre:
        return "Pre-seed"
    if re.search(r"\bseed\b", low):
        return "Seed"
    return ""


def _amount(sentence: str) -> str:
    """The figure in the raise clause, not an earlier mention in a headline."""
    verb = re.search(r"\b(?:has raised|today announced|announced|raised|lands|landed|secures|secured)\b", sentence, re.I)
    scope = sentence[verb.end():] if verb else sentence
    m = AMOUNT.search(scope) or AMOUNT.search(sentence)
    if not m:
        return ""
    unit = m.group("unit")
    gap = "" if unit[:1].lower() in "mb" and unit.lower() in {"m", "b", "bn"} else " "
    return f"{m.group('cur')}{m.group('num')}{gap}{unit}"


def _company(chunk: str, sentence: str) -> str:
    hm = re.match(r"([A-Z][A-Za-z0-9&'.]+(?:\s+[A-Z][A-Za-z0-9&'.]+){0,3})\s+[–—-]\s+\$", chunk)
    if hm:
        return hm.group(1).strip()
    for pat in (r"\b([A-Z][A-Za-z0-9&'.]+(?:\s+[A-Z][A-Za-z0-9&'.]+){0,3})\s+today announced",
                r"\b([A-Z][A-Za-z0-9&'.]+(?:\s+[A-Z][A-Za-z0-9&'.]+){0,3})\s*,",
                r"\b([A-Z][A-Za-z0-9&'.]+(?:\s+[A-Z][A-Za-z0-9&'.]+){0,3})\s+has raised"):
        m = re.search(pat, sentence) or re.search(pat, chunk)
        if m:
            name = m.group(1).strip()
            if name.lower() not in {"the", "series", "french", "ai", "a"}:
                return name
    return ""


def _hit(alias: str, text: str) -> bool:
    return re.search(rf"\b{re.escape(alias)}\b", text, re.I) is not None


def _roles(sentence: str, firms: list[dict]) -> list[tuple[dict, str]]:
    """Firms named in this round's sentence. 'led by' is a lead; any other mention in the sentence joined."""
    led_m = re.search(r"led by (?P<rest>.+?)(?:\.|$| with participation\b)", sentence, re.I)
    led = led_m.group("rest") if led_m else ""
    out = []
    for firm in firms:
        aliases = sorted(firm["aliases"], key=len, reverse=True)
        if not any(_hit(a, sentence) for a in aliases):
            continue
        role = "led" if led and any(_hit(a, led) for a in aliases) else "joined"
        out.append((firm, role))
    return out


def _sector_ids(text: str, sectors: list[dict]) -> list[str]:
    scope = text[:800]
    return [s["id"] for s in sectors if any(re.search(k, scope, re.I) for k in s["keywords"])]


def extract_deals(item: dict, firms: list[dict], sectors: list[dict] | None = None) -> list[dict]:
    """Deals in one fetched item. Investors are catalog firms named in the round sentence, nowhere else."""
    sectors = sectors if sectors is not None else DEFAULT_SECTORS
    text = item.get("text") or " ".join(x for x in (item.get("title"), item.get("summary")) if x)
    deals = []
    norm = _norm_space(text)
    for chunk in _chunks(text):
        if FUND_CLOSE.search(chunk) and not EARLY.search(chunk):
            continue
        for sentence in _round_sentences(chunk):
            rnd = _norm_round(sentence)
            if not rnd:
                continue
            company = _company(sentence, sentence)
            if not company:
                continue
            quote = sentence.strip()
            at = quote.find(company)
            if at > 0:
                quote = quote[at:]
            if quote not in norm and quote not in text:
                continue
            matched = _roles(sentence, firms)
            if not matched:
                continue
            sids = _sector_ids(sentence, sectors)
            if not sids:
                continue
            deals.append({
            "company": company,
            "round": rnd,
            "amount": _amount(sentence),
            "quote": quote,
            "url": item.get("url") or "",
            "source": item.get("source") or "",
            "published": item.get("published") or "",
            "title": item.get("title") or "",
            "firms": [{"name": f["name"], "role": role} for f, role in matched],
            "sectors": sids,
        })
    return deals


def _when(s: str) -> datetime:
    try:
        d = datetime.fromisoformat(s)
    except ValueError:
        return datetime.min.replace(tzinfo=timezone.utc)
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def choose(items: list[dict], firms: list[dict], opts: dict | None = None) -> tuple[dict | None, str]:
    """The sector with the most qualifying firms, or (None, why) when none reaches min_firms."""
    opts = opts or {}
    sectors = opts.get("sectors") or DEFAULT_SECTORS
    min_firms = int(opts.get("min_firms", MIN_FIRMS))
    max_firms = int(opts.get("max_firms", MAX_FIRMS))
    per_firm = int(opts.get("deals_per_firm", DEALS_PER_FIRM))
    by_sector: dict[str, list[dict]] = {s["id"]: [] for s in sectors}
    for item in items:
        for deal in extract_deals(item, firms, sectors):
            for sid in deal["sectors"]:
                by_sector.setdefault(sid, []).append(deal)
    ranked = []
    for s in sectors:
        grouped = _group(by_sector.get(s["id"]) or [], firms, per_firm)
        ranked.append((s, grouped))
    ranked.sort(key=lambda sg: (-len(sg[1]), sectors.index(sg[0]) if sg[0] in sectors else 99))
    bits = [f"{s['name']}: {len(g)} firm{'s' if len(g) != 1 else ''}" for s, g in ranked if g or s["id"] in ("ai", "robotics", "fintech")]
    # Always report every sector that had at least one parsed deal, plus a short empty note.
    detail = ", ".join(f"{s['name']}: {len(g)}" for s, g in ranked)
    if not ranked or len(ranked[0][1]) < min_firms:
        best_n = len(ranked[0][1]) if ranked else 0
        best = ranked[0][0]["name"] if ranked else "none"
        return None, (f"investor map skipped: {best} has {best_n} firm{'s' if best_n != 1 else ''} with a sourced "
                      f"seed, pre-seed, or Series A deal (need {min_firms}). {detail}")
    sector, grouped = ranked[0]
    picked = grouped[:max_firms]
    return {
        "sector": sector,
        "firms": picked,
        "skipped_sectors": detail,
    }, f"investor map: {sector['name']} with {len(picked)} firms. {detail}"


def _group(deals: list[dict], firms: list[dict], per_firm: int) -> list[dict]:
    """One row per firm that led or joined, newest deals first, capped."""
    by_name = {f["name"]: f for f in firms}
    rows: dict[str, dict] = {}
    seen = set()
    for deal in sorted(deals, key=lambda d: _when(d["published"]), reverse=True):
        key = (deal["url"], deal["company"], deal["round"])
        if key in seen:
            continue
        seen.add(key)
        for part in deal["firms"]:
            firm = by_name.get(part["name"])
            if not firm:
                continue
            row = rows.setdefault(part["name"], {"firm": firm, "deals": []})
            if len(row["deals"]) >= per_firm:
                continue
            if any(d["url"] == deal["url"] and d["company"] == deal["company"] for d in row["deals"]):
                continue
            row["deals"].append({**deal, "role": part["role"]})
    ordered = sorted(rows.values(), key=lambda r: (-len(r["deals"]), -_when(r["deals"][0]["published"]).timestamp(), r["firm"]["name"]))
    return [r for r in ordered if r["deals"]]


def speak_int(n: int) -> str:
    if n < 20:
        return _ONES[n]
    if n < 100:
        tens, ones = divmod(n, 10)
        return _TENS[tens] if ones == 0 else f"{_TENS[tens]}-{_ONES[ones]}"
    return str(n)


def speak_amount(amount: str) -> str:
    """Read a sourced figure aloud. Empty when the amount is missing or not a plain currency figure."""
    m = AMOUNT.search(amount or "")
    if not m:
        return ""
    num = m.group("num")
    unit = m.group("unit").lower()
    scale = "billion" if unit in {"b", "bn", "billion"} else "million"
    if "." in num:
        whole, frac = num.split(".", 1)
        spoken = f"{speak_int(int(whole))} point {' '.join(speak_int(int(d)) for d in frac)}"
    else:
        spoken = speak_int(int(num))
    cur = {"$": "dollars", "€": "euros", "£": "pounds"}[m.group("cur")]
    return f"{spoken} {scale} {cur}"


def _count_word(n: int) -> str:
    return speak_int(n) if n < 100 else str(n)


def slug_tag(name: str) -> str:
    s = re.sub(r"[^a-z0-9]", "", (name or "").lower())
    return f"#{s}" if s else ""


def hashtags(sector_tag: str, firm_names: list[str]) -> list[str]:
    """The sector, then each firm, then #venturecapital. Nothing else."""
    tags = []
    st = slug_tag(sector_tag)
    if st:
        tags.append(st)
    for name in firm_names:
        t = slug_tag(name)
        if t and t not in tags:
            tags.append(t)
    if "#venturecapital" not in tags:
        tags.append("#venturecapital")
    return tags


def _round_family(deals: list[dict]) -> str:
    kinds = []
    for d in deals:
        r = d["round"]
        for part in ("Pre-seed", "Seed", "Series A"):
            if part in r and part not in kinds:
                kinds.append(part)
    said = {"Pre-seed": "pre-seed", "Seed": "seed", "Series A": "Series A"}
    return " and ".join(said[k] for k in kinds) if kinds else "early"


def _poss(name: str) -> str:
    return name + ("'" if name.endswith("s") else "'s")


def when_phrase(deals: list[dict], today: date) -> str:
    """A time claim only when every deal's published date supports it. Otherwise no time claim."""
    dates = []
    for d in deals:
        raw = d.get("published") or ""
        try:
            dt = datetime.fromisoformat(raw)
        except ValueError:
            return ""
        dates.append(dt.date())
    if not dates:
        return ""
    if all(dt.year == today.year and dt.month == today.month for dt in dates):
        return "this month"
    span = (today - min(dates)).days
    if span < 0:
        return ""
    if span == 0:
        return "today"
    return f"in the last {_count_word(span)} days"


def hook_line(n: int, sector_name: str, when: str = "") -> str:
    """Paradox opener, then a count the fact sheet supports. The time words come from when_phrase."""
    word = _count_word(n)
    line = f"Everyone pitches the same famous firms. These {word} wrote the first checks in {sector_name}"
    if when:
        line += f" {when}"
    return line + "."


def _round_said(rnd: str) -> str:
    return {"Seed": "seed round", "Pre-seed": "pre-seed round", "Pre-seed and seed": "pre-seed and seed round"}.get(rnd, rnd)


def _as_adjective(spoken: str) -> str:
    """'fifty million dollars' -> 'fifty million dollar', so it can sit in front of the round."""
    return spoken.replace(" dollars", " dollar").replace(" euros", " euro").replace(" pounds", " pound")


def firm_narration(row: dict) -> str:
    firm = row["firm"]
    bits = [f"{firm['name']}, out of {firm['city']}."]
    for d in row["deals"]:
        money = speak_amount(d["amount"])
        figure = f"a {_as_adjective(money)} " if money else "the "
        # Role stays on the deal record. Aggregator "led by" lines disagree with company announcements.
        bits.append(f"It backed {figure}{_round_said(d['round'])} for {d['company']}.")
    return " ".join(bits)


def payoff(firms: list[dict], sector_name: str) -> str:
    deals = _unique_deals(firms)
    return (f"That is {_count_word(len(firms))} firms and {_count_word(len(deals))} {_round_family(deals)} "
            f"rounds in {sector_name}. {SAVE_LINE}")


def _unique_deals(rows: list[dict]) -> list[dict]:
    out, seen = [], set()
    for row in rows:
        for d in row["deals"]:
            key = (d["url"], d["company"], d["round"])
            if key not in seen:
                seen.add(key)
                out.append(d)
    return out


def story(rows: list[dict], sector_name: str) -> str:
    """YouTube description: a short retelling of the same facts, then the save line."""
    sentences = [f"{MARKER} in {sector_name}."]
    for deal in _unique_deals(rows):
        backers = []
        for row in rows:
            for d in row["deals"]:
                if d["url"] == deal["url"] and d["company"] == deal["company"]:
                    backers.append(row)
        if not backers:
            continue
        amt = f"{deal['amount']} " if deal["amount"] else ""
        owned = _poss(deal["company"])

        def who(group):
            cities = {r["firm"]["city"] for r in group}
            names = " and ".join(r["firm"]["name"] for r in group)
            if len(cities) == 1:
                return f"{names} in {cities.pop()}"
            return ", ".join(f"{r['firm']['name']} in {r['firm']['city']}" for r in group)

        sentences.append(f"{who(backers)} backed {owned} {amt}{deal['round']}.")
    sentences.append(SAVE_LINE)
    return " ".join(sentences)


def check_script(ep: dict, rows: list[dict]) -> None:
    """Refuse a script that adds a firm, a company, a dollar figure, or an investment verdict."""
    from .write import META
    narration = " ".join(s["narration"] for s in ep["scenes"])
    if JUDGMENT.search(narration) or META.search(narration):
        raise ValueError("investor map script judges an investment or talks about its source")
    if "$" in narration or "€" in narration or "£" in narration:
        raise ValueError("investor map narration must speak figures, not paste a price token")
    selected = {r["firm"]["name"] for r in rows}
    companies = {d["company"] for r in rows for d in r["deals"]}
    for name in selected:
        if name not in narration:
            raise ValueError(f"script dropped {name}")
    for company in companies:
        if company not in narration:
            raise ValueError(f"script dropped {company}")
    if SAVE_LINE not in narration:
        raise ValueError("script is missing the save line")
    if re.search(r"\b(led|joined)\b", narration, re.I):
        raise ValueError("investor map narration assigns a lead or a participant")
    # A catalog firm that was not selected must not be named.
    for firm in load_headquarters():
        if firm["name"] not in selected and _hit(firm["name"], narration):
            raise ValueError(f"script names {firm['name']}, which is not in this fact sheet")


def build_episode(chosen: dict, today: date) -> tuple[dict, dict]:
    sector = chosen["sector"]
    rows = chosen["firms"]
    n = len(rows)
    deals = _unique_deals(rows)
    hook = hook_line(n, sector["name"], when_phrase(deals, today))
    scenes = [{"kind": "hook", "narration": hook}]
    for row in rows:
        scenes.append({"kind": "map", "narration": firm_narration(row), "firm": row["firm"]["name"]})
    end = payoff(rows, sector["name"])
    scenes.append({"kind": "take", "narration": end})
    tags = hashtags(sector.get("tag") or sector["name"], [r["firm"]["name"] for r in rows])
    description = story(rows, sector["name"])
    title = f"{MARKER} in {sector['name']}"
    home = rows[0]["firm"]
    investors = [{
        "name": r["firm"]["name"],
        "lead": any(d["role"] == "led" for d in r["deals"]),
        "city": {"name": r["firm"]["city"], "lat": r["firm"]["lat"], "lon": r["firm"]["lon"]},
    } for r in rows]
    firms = [{
        "name": r["firm"]["name"],
        "city": {"name": r["firm"]["city"], "lat": r["firm"]["lat"], "lon": r["firm"]["lon"]},
        "hq_source": r["firm"]["source_url"],
        "hq_basis": r["firm"]["basis"],
        "deals": [{
            "company": d["company"], "round": d["round"], "amount": d["amount"], "role": d["role"],
            "source": d["source"], "url": d["url"], "quote": d["quote"], "published": d["published"],
        } for d in r["deals"]],
    } for r in rows]
    ep = {
        "id": f"{today.isoformat()}-investor-map-{sector['id']}",
        "format": FORMAT,
        "date": f"{today:%b} {today.day}, {today:%Y}",
        "series": SERIES,
        "kicker": f"{sector['name'].upper()} · FIRST CHECKS",
        "headline": hook,
        "hookText": f"FIRST CHECKS IN {sector['name'].upper()}",
        "sector": {"id": sector["id"], "name": sector["name"], "tag": sector.get("tag") or sector["id"]},
        "company": {
            "name": sector["name"],
            "what": "Who writes the first checks",
            "city": {"name": home["city"], "lat": home["lat"], "lon": home["lon"]},
        },
        "deal": {"amount": f"{n} firms", "amountValue": n, "round": _round_family(deals)},
        "investors": investors,
        "firms": firms,
        "hashtags": tags,
        "take": end,
        "question": "",
        "youtube": {"title": title, "description": description},
        "source": {"name": deals[0]["source"], "url": deals[0]["url"], "title": deals[0].get("title") or ""},
        "scenes": scenes,
    }
    facts = []
    for r in rows:
        facts.append(f"{r['firm']['name']} city {r['firm']['city']} ({r['firm']['basis']}): {r['firm']['source_url']}")
        for d in r["deals"]:
            # role is kept on the deal for the record. The quote is the source's wording, not a claim we publish.
            facts.append(f"{r['firm']['name']} (parsed role {d['role']}, not spoken) {d['company']} {d['amount']} {d['round']}: \"{d['quote']}\" {d['url']}")
    review = {
        "status": "draft",
        "format": FORMAT,
        "pick_reason": chosen.get("skipped_sectors") or "",
        "amount_evidence": "; ".join(f"{d['company']} {d['amount']}".strip() for d in deals),
        "chart_evidence": [],
        "facts_to_check": facts,
        "first_comment": "Which sector should we map next?",
        "hashtags": tags,
    }
    check_script(ep, rows)
    public = ep["youtube"]["description"] + "\n" + caption_for(ep)
    if re.search(r"\b(led|joined)\b", public, re.I):
        raise ValueError("caption or YouTube description assigns a lead or a participant")
    return ep, review


def caption_for(ep: dict) -> str:
    """Social caption. Opens with the marker so stats can tag format=investor-map, then the save line and hashtags."""
    lines = [f"{MARKER} in {ep['sector']['name']}.", ""]
    for firm in ep["firms"]:
        for d in firm["deals"]:
            amt = f"{d['amount']} " if d["amount"] else ""
            lines.append(f"{firm['name']} ({firm['city']['name']}) backed {_poss(d['company'])} {amt}{d['round']}.")
    lines += ["", SAVE_LINE, "", " ".join(ep["hashtags"])]
    return "\n".join(lines).strip() + "\n"


def youtube_text(ep: dict) -> str:
    """YouTube description: the short story, then the same hashtags."""
    return ep["youtube"]["description"].strip() + "\n\n" + " ".join(ep["hashtags"]) + "\n"


def guard_public(posting: dict, ep: dict, *extra: str) -> None:
    """Use the price guard when captions.py has it (PR #46). On main, that function is absent and this is a no-op."""
    from . import captions
    reject = getattr(captions, "reject_episode", None)
    if reject:
        reject(ep, posting, *extra)
        return
    reject_text = getattr(captions, "reject_service_price", None)
    if reject_text:
        reject_text(*extra, posting=posting)


def digest_lines(n: int, ep: dict, rv: dict) -> list[str]:
    words = sum(len(s["narration"].split()) for s in ep["scenes"])
    lines = [
        f"## {n}. {MARKER} in {ep['sector']['name']} ({len(ep['firms'])} firms, ~{round(words / 2.8)}s)",
        "Format: `investor-map`. Approve it with the other numbers. It is rendered and scheduled the same way, "
        "and it counts toward the daily video cap.",
        "",
        f"> **On screen:** {ep.get('hookText', '')}",
        f"> **Hook:** {ep['scenes'][0]['narration']}",
        f"> **Payoff:** {ep['take']}",
        f"> **Hashtags:** {' '.join(ep['hashtags'])}",
        "",
        "**Firms and deals, each from a fetched source:**",
    ]
    for firm in ep["firms"]:
        for d in firm["deals"]:
            lines.append(
                f"- {firm['name']} ({firm['city']['name']}) backed {d['company']} {d['amount']} {d['round']} "
                f"([{d['source']}]({d['url']}))"
            )
    lines += ["", "**Check:**"]
    lines += [f"- {x}" for x in rv.get("facts_to_check") or []]
    if rv.get("first_comment"):
        lines += ["", f"> **Your first comment:** {rv['first_comment']}"]
    lines += ["", "<details><summary>Full script</summary>", ""]
    lines += [f"**{s['kind'].upper()}:** {s['narration']}  " for s in ep["scenes"]]
    lines += ["", "</details>", ""]
    return lines


def _candidate(item: dict) -> bool:
    blob = f"{item.get('title', '')} {item.get('summary', '')}"
    return bool(BODY_HINT.search(blob))


def collect(cfg, log=print) -> list[dict]:
    """Inbox items plus the same RSS feeds, with article text for early-round and funding-report stories.

    The text on each item is what the pipeline fetched. Later steps may only quote it.
    """
    from .config import user_agent
    from .fetch import LOCKED, _clean, article_text, feeds, is_funding
    from .fetch import _when as feed_when
    import feedparser
    import requests

    s = settings(cfg)
    cutoff = datetime.now(timezone.utc) - timedelta(days=s["lookback_days"])
    kw = (cfg.get("sources") or {}).get("funding_keywords") or []
    have: dict[str, dict] = {}
    try:
        from .fetch import load_inbox
        for item in load_inbox(cfg):
            have[item["url"]] = dict(item)
    except Exception:
        pass
    for f in feeds(cfg):
        try:
            r = requests.get(f["url"], headers={"User-Agent": user_agent(cfg)}, timeout=30)
            r.raise_for_status()
            parsed = feedparser.parse(r.content)
        except Exception as e:
            log(f"  investor map feed {f['name']}: {e}")
            continue
        for e in parsed.entries:
            title, link = _clean(e.get("title", "")), e.get("link", "")
            if not link or not is_funding(title, kw):
                continue
            published = feed_when(e).isoformat()
            if feed_when(e) < cutoff:
                continue
            row = have.get(link) or {
                "title": title, "url": link, "source": f["name"], "published": published,
                "summary": _clean(e.get("summary", ""))[:1500],
            }
            row.setdefault("summary", _clean(e.get("summary", ""))[:1500])
            have[link] = row
    items = [i for i in have.values() if _when(i.get("published") or "") >= cutoff]
    fetched = 0
    for item in items:
        if item.get("text") or not _candidate(item) or fetched >= 24:
            continue
        if LOCKED.search(item.get("url") or ""):
            item["text"] = item.get("summary") or ""
            continue
        body = article_text(cfg, item["url"])
        # The quote has to be a contiguous span of one fetched document. Glue the headline on only when
        # the body came back too short to hold the round.
        item["text"] = body if len(body) > 400 else _norm_space(f"{item.get('title', '')} {item.get('summary', '')} {body}")
        fetched += 1
    log(f"  investor map: {len(items)} recent funding items, {fetched} articles read")
    return items


def draft(cfg, log=print, today: date | None = None, items: list[dict] | None = None):
    """Write today's investor-map draft, or None when it is not a scheduled day or the data is too thin."""
    today = today or date.today()
    if not due(cfg, today):
        log(f"  investor map: {today:%A} is not a scheduled day")
        return None
    from . import write
    opts = settings(cfg)
    firms = load_headquarters()
    if items is None:
        items = collect(cfg, log)
    chosen, report = choose(items, firms, opts)
    log(f"  {report}")
    if not chosen:
        return None
    ep, review = build_episode(chosen, today)
    guard_public(cfg.get("posting") or {}, ep, caption_for(ep), youtube_text(ep))
    path = write.draft_paths(cfg, ep["id"])[0]
    if path.exists():
        old = write.load_draft(cfg, ep["id"])
        if old["review"].get("status") in ("approved", "posted"):
            log(f"  investor map: {ep['id']} is already {old['review']['status']}")
            return None
    write.save_draft(cfg, ep, review)
    log(f"script {ep['sector']['name']}:")
    for s in ep["scenes"]:
        log(f"  {s['kind'].upper()}: {s['narration']}")
    return ep


def publish(cfg, ep: dict, video, first_comment: str, log, schedule, live_count: int) -> None:
    """Hand an approved investor-map video to Postiz on the same path as the other daily videos.

    YouTube gets the short story as its description. Every other channel gets the caption. The ledger
    column format=investor-map is set on the way out. With no Postiz key, the caption is printed and
    nothing is scheduled.
    """
    from . import captions as cta
    from .tags import captions_by_platform, handles_for, tag_line, with_tags
    posting = cfg["posting"]
    social, yt = caption_for(ep), youtube_text(ep)
    guard_public(posting, ep, social, yt, first_comment or "")
    social, variant = cta.apply(posting, social, live_count)
    yt, _ = cta.apply(posting, yt, live_count)
    try:
        per = captions_by_platform(cfg, ep, social, log) or {}
    except Exception as e:
        log(f"  tags skipped: {e}")
        per = {}
    ch, inv = handles_for(cfg, ep, "youtube", log=log)
    per["youtube"] = with_tags(yt, tag_line(ch, inv, (posting.get("tags") or {}).get("max", 4)), "youtube")
    if not posting.get("api_key"):
        log(social)
        log(f"  youtube description:\n{yt}")
        return
    c = cta.settings(posting)
    comments = {n: first_comment for n in c["first_comment_platforms"]} if first_comment and c["enabled"] else None
    slots = posting.get("investor_map_slots") or ["14:00"]
    schedule(cfg, ep["id"], [video], social, ep["youtube"]["title"][:100], slots, ep["sector"]["name"],
             extra={"format": FORMAT, "cta": variant}, comments=comments, captions=per)


def produce(cfg, draft_obj: dict, log=print, silent: bool = False):
    """Narrate (unless silent), render the InvestorMap composition, and return (episode, mp4 path)."""
    from .render import render
    from . import write
    ep = draft_obj["episode"]
    check_script(ep, [{"firm": {"name": f["name"], "city": f["city"]["name"]}, "deals": f["deals"]} for f in ep["firms"]])
    # check_script wants firm rows shaped like choose(); the names and companies are what it checks.
    guard_public(cfg.get("posting") or {}, ep, caption_for(ep), youtube_text(ep))
    bad = [s for sc in ep["scenes"] for s in re.split(r"(?<=[.!?])\s+", sc["narration"]) if write.META.search(s) or JUDGMENT.search(s)]
    if bad:
        raise SystemExit(f"{ep['id']} not made: {bad}")
    if silent:
        ep = {**ep, "scenes": [{k: v for k, v in s.items() if k not in ("audio", "words", "durationSec")} for s in ep["scenes"]]}
    else:
        from .tts import narrate
        ep = narrate(cfg, ep, log)
    video = render(cfg, ep, log)
    return ep, video
