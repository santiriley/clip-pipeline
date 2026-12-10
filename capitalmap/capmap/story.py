"""Story-shape variant, deal scoring, packaging, and format tags. No network and no model calls.

`investor-map` is reserved for the investor-map-series branch. This module accepts the tag and never assigns it.
`tiktok-carousel` is reserved too: the carousel posts here are still images, not a TikTok carousel.
"""
import csv
import re

# Names the picker boosts. The value is the canonical id used for de-dupe.
FAMOUS = (
    ("meta", "meta"),
    ("facebook", "meta"),
    ("tesla", "tesla"),
    ("spacex", "spacex"),
    ("space x", "spacex"),
    ("openai", "openai"),
    ("nvidia", "nvidia"),
    ("a16z", "a16z"),
    ("andreessen horowitz", "a16z"),
    ("andreessen", "a16z"),
)

# Tags this branch knows. investor-map and tiktok-carousel are reserved and not produced here.
RESERVED_FORMATS = ("investor-map", "tiktok-carousel")
ASSIGNED_FORMATS = ("deal", "famous-stake", "origin", "carousel", "yc", "roundup")

_MA = re.compile(r"\b(acquir\w*|merger|merged|snaps up)\b", re.I)
_HUGE = re.compile(r"\b(billion|\$\s*\d+(?:\.\d+)?\s*b)\b", re.I)
_FIGHT = re.compile(
    r"\b(valuation fight|down round|marked down|valuation cut|disagree\w* on (?:the )?valuation|"
    r"walked away over (?:the )?valuation)\b", re.I)
_YOUNG = re.compile(r"\b(dropped out|year-old|years old|teen(?:age)?|college founder|student founder)\b", re.I)
_FAST = re.compile(r"\b(in \d+ months|months later|weeks later|tripled|quadrupled|10x|doubled)\b", re.I)
_INFRA = re.compile(r"\b(infrastructure|developer tools?|devtools|b2b platform)\b", re.I)
_ORIGIN = re.compile(
    r"\b(founded|co-founded|cofounded|started|origin|pivot(?:ed)?|began|first office|dropped out|garage)\b", re.I)

_CONTROL = {"min_words": 130, "max_words": 150, "min_seconds": 45, "max_seconds": 55}
_STORY = {"min_words": 170, "max_words": 200, "min_seconds": 65, "max_seconds": 80, "voice_speed": 1.05}

STORY_ADDENDUM = """

STORY-SHAPE VARIANT for this episode. Ignore the 130 to 150 word and 45 to 55 second targets above.
Narration is {min_words} to {max_words} words and the video must land between {min_seconds} and {max_seconds} seconds.
Open on one sourced sentence: a name the article actually uses, plus the number the article states. Use
"X didn't [obvious], they [real]" only when the article states both halves. Then explain the cause in order: who,
where, how much, what the company does, and the fact that makes the opening true. End on a payoff line that answers
the opening with another sourced fact and echoes the opening line, so a replay feels like one loop. No end card.
That line is the take's last sentence and the `question` field. It is not a
yes/no question and it does not say whether the round worked or was a good investment. Around 75% of the narration,
one sentence re-opens the How or Why puzzle in new words before that payoff. hook_text is a sourced fact
in capitals, for example "$30B VALUATION. MONTHS AFTER ITS LAST ROUND." Keep each scene short so the picture cuts
often. If the source is too thin for {min_words} words of real substance, set usable to false.
"""

# Ordinary words and round-words. Anything left in an all-caps hook_text is treated as a name that must be sourced.
HOOK_STOP = {
    "a", "an", "the", "it", "its", "it's", "their", "they", "them", "this", "that", "these", "those",
    "after", "before", "between", "during", "about", "above", "below", "over", "under", "into", "out",
    "from", "and", "or", "not", "no", "nor", "but", "yet", "so", "if", "than", "then", "just", "only",
    "new", "old", "last", "next", "first", "early", "late", "ago", "later", "now", "still", "already",
    "in", "on", "of", "to", "for", "with", "at", "by", "per", "via", "vs", "versus", "up", "down",
    "is", "are", "was", "were", "be", "been", "has", "have", "had", "did", "didn't", "didnt", "does",
    "do", "back", "backs", "backed", "its", "his", "her", "who", "what", "when", "where", "how", "why",
    "months", "month", "weeks", "week", "days", "day", "years", "year", "round", "rounds", "series",
    "valuation", "valued", "raised", "raises", "raise", "raising", "closed", "closes", "funding", "funded",
    "seed", "growth", "check", "checks", "lead", "led", "leads", "firm", "firms", "fund", "funds",
    "company", "companies", "startup", "startups", "capital", "ventures", "venture", "partners", "labs",
    "group", "inc", "co", "ai", "product", "products", "plumbing", "infrastructure", "billion", "million",
    "thousand", "dollars", "dollar", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety", "hundred",
    "paid", "off", "payoff", "worked", "smart", "bet", "bets", "good", "bad", "winner", "loser", "genius",
    "angels", "angel", "insiders", "insider", "insiders'", "people", "person", "staff", "former", "safety",
    "text", "platform", "detection", "round", "seed", "series", "valuation", "months",
}

_JUDGMENT = re.compile(
    r"\b(paid off|pays off|payoff|smart bet|good bet|bad bet|overvalued|undervalued|"
    r"good investment|bad investment|it worked|genius move)\b",
    re.I)
_AMOUNT = re.compile(r"\$[\d.,]+\s*[kmb]?\b", re.I)
_WORD = re.compile(r"[A-Za-z][A-Za-z0-9'’]*")


def hook_judgment(text: str) -> bool:
    """True when a hook scores whether the story worked or was a good investment."""
    return bool(_JUDGMENT.search(text or ""))


def _norm_token(word: str) -> str:
    """OpenAI's / OpenAI’s -> openai. Case and trailing punctuation drop out."""
    word = (word or "").replace("’", "'").replace("`", "'").strip("'-.\"")
    word = re.sub(r"'s$", "", word, flags=re.I)
    return word.lower()


def _norm_text(text: str) -> str:
    text = (text or "").replace("’", "'").replace("`", "'")
    text = re.sub(r"'s\b", "", text, flags=re.I)
    return text.lower()


def _words(text: str) -> list[str]:
    return [w.strip("'-.\"") for w in _WORD.findall(_AMOUNT.sub(" ", text or "")) if len(w.strip("'-.\"")) >= 2]


def _is_all_caps(text: str) -> bool:
    letters = [c for c in text or "" if c.isalpha()]
    return bool(letters) and sum(1 for c in letters if c.isupper()) / len(letters) > 0.6


def _name_tokens(text: str) -> list[str]:
    """Names only. Dictionary words never count, including when hook_text is all capitals.

    Mixed-case narration: a capitalized word that is not an ordinary word.
    All-caps hook_text: the same ordinary-word list, checked later without caring about case.
    """
    if not text:
        return []
    if _is_all_caps(text):
        return [w for w in _words(text) if _norm_token(w) not in HOOK_STOP]
    out = []
    for sent in re.split(r"(?<=[.!?])\s+", text.strip()):
        for word in _words(sent):
            if _norm_token(word) in HOOK_STOP:
                continue
            if word[0].isupper() or word.isupper():
                out.append(word)
    return out


def source_name_keys(sources: list[str], entities: list[str] | None = None) -> set[str]:
    """Company and investor names, plus words the source itself capitalizes."""
    keys = set()
    for name in entities or []:
        for word in _words(name):
            key = _norm_token(word)
            if key and key not in HOOK_STOP:
                keys.add(key)
    for src in sources:
        if _is_all_caps(src):
            continue
        for sent in re.split(r"(?<=[.!?])\s+", (src or "").strip()):
            words = _words(sent)
            for i, word in enumerate(words):
                if not word[0].isupper():
                    continue
                if i == 0 and not word.isupper() and _norm_token(word) in HOOK_STOP:
                    continue
                key = _norm_token(word)
                if key and key not in HOOK_STOP:
                    keys.add(key)
    return keys


def unsourced_hook_nouns(text: str, *sources: str, entities: list[str] | None = None) -> list[str]:
    """Proper nouns in a hook that are not a deal name and not a capitalized source word.

    Possessives match the base name: OpenAI's and OpenAI’s both count as OpenAI.
    """
    blob = _norm_text(" ".join(s or "" for s in sources))
    allowed = source_name_keys(list(sources), entities)
    missing = []
    seen = set()
    for word in _name_tokens(text):
        key = _norm_token(word)
        if not key or key in seen or key in HOOK_STOP:
            continue
        seen.add(key)
        if key in allowed or re.search(r"(?<![a-z0-9])" + re.escape(key) + r"(?![a-z0-9])", blob):
            continue
        missing.append(word)
    return missing


def safe_hook(company: str, amount: str = "", round_name: str = "") -> tuple[str, str]:
    """A hook that uses only the company and the round figures already on the draft."""
    company = (company or "The company").strip()
    amount = (amount or "").strip()
    rnd = (round_name or "").strip()
    if amount and rnd:
        narr = f"{company} raised {amount} in its {rnd}."
        hook = f"{amount} {rnd}".upper()
    elif amount:
        narr = f"{company} raised {amount}."
        hook = amount.upper()
    else:
        narr = f"{company} closed a round."
        hook = company.upper()
    return narr, hook[:64]


def _blob(*parts) -> str:
    return " ".join(str(p) for p in parts if p).lower()


def famous_ids(text: str) -> set[str]:
    t = (text or "").lower()
    found = set()
    for needle, canon in FAMOUS:
        if re.search(r"(?<![a-z0-9])" + re.escape(needle) + r"(?![a-z0-9])", t):
            found.add(canon)
    return found


def is_ma(text: str) -> bool:
    return bool(_MA.search(text or ""))


def is_mega_ma(text: str) -> bool:
    t = text or ""
    return is_ma(t) and (bool(_HUGE.search(t)) or bool(famous_ids(t)))


def is_valuation_fight(text: str) -> bool:
    return bool(_FIGHT.search(text or ""))


def famous_stake(text: str) -> bool:
    """Big-name stake, mega M&A, or a valuation fight. Small unknown acquisitions are not this bucket."""
    t = text or ""
    if famous_ids(t):
        return True
    if is_mega_ma(t):
        return True
    return is_valuation_fight(t)


def surprise_bonus(text: str) -> int:
    """Appeal adjustment, capped. Famous names and mega M&A go up; unknown B2B infrastructure goes down."""
    t = text or ""
    famous = bool(famous_ids(t))
    bonus = 0
    if famous:
        bonus += 3
    if is_mega_ma(t):
        bonus += 3
    elif is_ma(t):
        bonus += 1
    if is_valuation_fight(t):
        bonus += 2
    if famous and _YOUNG.search(t):
        bonus += 2
    if _HUGE.search(t):
        bonus += 1
    if _FAST.search(t):
        bonus += 1
    if _INFRA.search(t) and not famous:
        bonus -= 3
    return max(-4, min(6, bonus))


def apply_surprise(ranked: list, by_id: dict) -> list:
    """Add the deterministic surprise weight, then sort best-first. Ties keep the incoming order."""
    for p in ranked:
        item = by_id.get(getattr(p, "id", ""), {}) or {}
        blob = _blob(
            item.get("title", ""), item.get("summary", ""),
            getattr(p, "reason", ""), getattr(p, "company", ""), getattr(p, "lead_investor", ""),
        )
        p.appeal = max(1, min(10, int(getattr(p, "appeal", 5)) + surprise_bonus(blob)))
    ranked.sort(key=lambda p: -p.appeal)
    return ranked


def script_spec(cfg: dict | None) -> dict:
    raw = ((cfg or {}).get("writer") or {}).get("script") or {}
    control = {**_CONTROL, **(raw.get("control") or {})}
    story = {**_STORY, **(raw.get("story_shape") or {})}
    mode = str(raw.get("mode") or "control").strip().lower().replace("_", "-")
    if mode not in ("control", "story-shape", "story", "ab", "a/b", "alternate"):
        mode = "control"
    return {"mode": mode, "control": control, "story_shape": story}


def ab_index(cfg: dict) -> int:
    """How many live deal posts are already on the ledger. The A/B alternates from this count."""
    path = cfg["work_dir"] / "ledger.csv"
    if not path.exists():
        return 0
    with path.open() as f:
        rows = list(csv.DictReader(f))
    gone = {r.get("postiz_post_ids") for r in rows if r.get("status") == "deleted"}
    n = 0
    for r in rows:
        if not r.get("scheduled_for") or r.get("postiz_post_ids") in gone:
            continue
        kind = (r.get("kind") or "").strip()
        ep = r.get("episode") or ""
        if kind == "deal" or (not kind and "-yc-" not in ep and "roundup" not in ep and "-origin-" not in ep):
            n += 1
    return n


def script_variant(cfg: dict | None, n: int = 0) -> str:
    """control, story-shape, or ab (even n = control, odd n = story-shape). Missing config stays on control."""
    mode = script_spec(cfg)["mode"]
    if mode in ("story-shape", "story"):
        return "story-shape"
    if mode in ("ab", "a/b", "alternate"):
        return "story-shape" if int(n) % 2 else "control"
    return "control"


def with_variant(style: str, cfg: dict | None, variant: str) -> str:
    if variant != "story-shape":
        return style
    spec = script_spec(cfg)["story_shape"]
    return style + STORY_ADDENDUM.format(
        min_words=int(spec["min_words"]), max_words=int(spec["max_words"]),
        min_seconds=int(spec["min_seconds"]), max_seconds=int(spec["max_seconds"]),
    )


def voice_speed(cfg: dict | None, ep: dict | None = None) -> float:
    """Control uses voice.speed. Story-shape uses writer.script.story_shape.voice_speed when set."""
    voice = ((cfg or {}).get("voice") or {})
    if ep and ep.get("scriptVariant") == "story-shape":
        speed = script_spec(cfg)["story_shape"].get("voice_speed")
        if speed is not None:
            return float(speed)
    return float(voice.get("speed", 1.12))


def test_format_for(text: str, episode_format: str = "deal") -> str:
    """Format tag for a post. investor-map is passed through; this module does not invent that episode."""
    fmt = (episode_format or "deal").strip().lower()
    if fmt in ("origin", "investor-map", "yc", "roundup", "carousel"):
        return fmt
    if famous_stake(text or ""):
        return "famous-stake"
    return "deal"


def origin_candidate(item: dict) -> bool:
    """True only when today's item already names a boosted company and a founding or pivot fact."""
    blob = _blob(item.get("title", ""), item.get("summary", ""))
    return bool(famous_ids(blob) and _ORIGIN.search(blob))


def tagify(name: str) -> str:
    name = re.sub(r"\([^)]*\)", " ", name or "")
    words = re.findall(r"[A-Za-z0-9]+", name)
    if not words:
        return ""
    if len(words) == 1 and words[0].islower():
        body = words[0]
    else:
        def piece(w: str) -> str:
            if w.isupper() and len(w) <= 4:
                return w
            return w[:1].upper() + w[1:].lower()
        body = "".join(piece(w) for w in words)
    if not 2 <= len(body) <= 40:
        return ""
    return "#" + body


def sector_name(ep: dict) -> str:
    kicker = ep.get("kicker") or ""
    parts = [p.strip() for p in re.split(r"[·|/]", kicker) if p.strip()]
    if len(parts) >= 2:
        return parts[-1]
    what = ((ep.get("company") or {}).get("what") or "").strip()
    words = re.findall(r"[A-Za-z0-9]+", what)
    stop = {"a", "an", "the", "and", "or", "of", "for", "to", "in", "on"}
    kept = [w for w in words if w.lower() not in stop]
    return " ".join(kept[:2])


def hashtags_for(ep: dict, posting: dict | None = None) -> list[str]:
    """Company, lead investor, sector, and #venturecapital. Fallback tags fill a thin episode."""
    posting = posting or {}
    tags: list[str] = []

    def add(tag: str) -> None:
        if tag and tag.lower() not in {t.lower() for t in tags}:
            tags.append(tag)

    company = (ep.get("company") or {}).get("name") or ""
    add(tagify(company))
    for inv in ep.get("investors") or []:
        if inv.get("lead"):
            add(tagify(inv.get("name") or ""))
        if len(tags) >= 4:
            break
    add(tagify(sector_name(ep)))
    add("#venturecapital")
    if not any(t.lower() != "#venturecapital" for t in tags):
        for raw in posting.get("hashtags") or ["#startups", "#funding", "#tech"]:
            add(raw if str(raw).startswith("#") else "#" + str(raw))
    if "#venturecapital" not in {t.lower() for t in tags}:
        add("#venturecapital")
    return tags[:6]


def curiosity_title(ep: dict) -> str:
    """A Why/How title. Origin episodes ask how the company started. No investment verdict."""
    name = ((ep.get("company") or {}).get("name") or "This company").strip()
    if (ep.get("format") or "") == "origin":
        return f"How did {name} start?"[:100]
    leads = [i.get("name") for i in (ep.get("investors") or []) if i.get("lead") and i.get("name")]
    amount = ((ep.get("deal") or {}).get("amount") or "").strip()
    if leads:
        return f"Why did {leads[0]} back {name}?"[:100]
    if amount:
        return f"Why did {name} raise {amount}?"[:100]
    return f"How did {name} put this round together?"[:100]


def youtube_description(ep: dict) -> str:
    """A short story summary for YouTube: the first three spoken sentences, then the source line."""
    sentences = []
    for scene in ep.get("scenes") or []:
        for sent in re.split(r"(?<=[.!?])\s+", (scene.get("narration") or "").strip()):
            sent = sent.strip()
            if sent:
                sentences.append(sent)
    summary = " ".join(sentences[:3]).strip()
    if len(summary) > 420:
        summary = summary[:419].rsplit(" ", 1)[0].rstrip(",;:") + "."
    outlet = re.sub(r" \(.*\)$", "", ((ep.get("source") or {}).get("name") or "").strip())
    credit = f"Source: {outlet}\nNot investment advice. AI voice." if outlet else "Not investment advice. AI voice."
    return (summary + "\n\n" + credit).strip()


def lead_frame(ep: dict) -> str:
    """name: the first frame is the famous name (and the amount chip). place: the map is the story."""
    if (ep.get("format") or "") == "origin":
        return "place"
    blob = _blob(
        ep.get("hookText"), ep.get("headline"),
        (ep.get("company") or {}).get("name"),
        " ".join((i.get("name") or "") for i in (ep.get("investors") or [])),
    )
    if famous_ids(blob) and (ep.get("format") or "deal") in ("deal", ""):
        return "name"
    return "place"


def hook_logo(ep: dict) -> bool:
    """True only when the company itself is the famous name, so an already-saved logo may sit on the hook.

    Investor logos are not bundled. A missing file still falls back to the name.
    """
    if lead_frame(ep) != "name":
        return False
    return bool(famous_ids((ep.get("company") or {}).get("name") or ""))


def marker_lines(ep: dict) -> list[str]:
    variant = ep.get("scriptVariant") or "control"
    if variant not in ("control", "story-shape"):
        variant = "control"
    fmt = (ep.get("testFormat") or "deal").strip().lower() or "deal"
    return [f"Variant: {variant}", f"Format: {fmt}"]
