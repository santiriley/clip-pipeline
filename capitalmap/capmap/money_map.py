"""Money Map: a historic or mainstream money deal, told as a geography puzzle on the globe.

Topics come from a hand-curated file (money_map_topics.yaml), not from the news feeds. A single
topic can also be a historic brief under briefs/ (type: historic), the same shape, validated
with the customer-brief loader's file lookup. The script is filled only from that topic:
the hook, the stake line, the payoff, the place names, and the fact sentences. Nothing is
posted on its own. The morning issue lists the draft, and approve still renders and schedules it.

Ledger and stats tag: format=money_map (the test_format value). One a day from the start date,
on a midday Costa Rica slot. It counts toward the daily video cap (4, or 5 on investor-map days).
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlparse

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

HERE = Path(__file__).resolve().parent.parent  # capitalmap/
FORMAT = "money_map"  # ledger / stats tag. Episode ids use the hyphen form money-map.
TEST_FORMAT = "money_map"
SERIES = "MONEY MAP"
MARKER = "Money Map"
START = date(2026, 12, 14)
# Midday Costa Rica. 12:00 is not on the deal (11:30), YC (12:30), reel, or investor-map lists.
# When the time test is off, 13:00 Eastern, which is 12:00 Costa Rica.
DEFAULT_SLOTS_CR = ["12:00"]
DEFAULT_SLOTS_ET = ["13:00"]
PER_DAY = 1
# Sports episodes in the rotation, by index. Consecutive daily posts then land 2 or 3 sports in each
# full week of the 30-topic run (weeks of 7 starting at 0), and sports days are never back to back.
SPORTS_INDEXES = (2, 5, 8, 10, 13, 16, 19, 22, 25)
FPS = 30
WPS = 2.8
PAD = 0.35
TAIL = 0.8
TARGET_LO = 75
TARGET_HI = 90
OPEN_LIMIT = 10  # seconds: at least three visual changes (new scenes) begin inside this window

_NUM = re.compile(r"\d+(?:\.\d+)?")
_URL = re.compile(r"^https?://\S+$")
_TITLE = re.compile(r"^(How|Why)\b.+\?$")
_HOOK = re.compile(r"^(How|Why)\b")


class Place(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, pattern=r"^[a-z0-9-]+$")
    name: str = Field(min_length=1)
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class ScriptLine(BaseModel):
    """One spoken scene. Used when a topic has a written script instead of the fallback fact list."""

    model_config = ConfigDict(extra="forbid")
    kind: str
    place: str
    narration: str

    @field_validator("kind")
    @classmethod
    def _kind(cls, v: str) -> str:
        if v not in ("hook", "map", "deal", "take"):
            raise ValueError("script kind must be hook, map, deal, or take")
        return v

    @field_validator("narration")
    @classmethod
    def _narr(cls, v: str) -> str:
        return " ".join(v.split())


class Fact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=400)
    source_url: str
    place: str = ""

    @field_validator("text")
    @classmethod
    def _text(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("fact text is empty")
        return v

    @field_validator("source_url")
    @classmethod
    def _url(cls, v: str) -> str:
        v = v.strip()
        if not _URL.match(v):
            raise ValueError("source_url must start with http:// or https://")
        host = urlparse(v).netloc
        if not host or "." not in host:
            raise ValueError("source_url needs a real host")
        return v


class Topic(BaseModel):
    """One historic-deal brief. The script may speak only these fields and the place names."""

    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, pattern=r"^[a-z0-9-]+$")
    title: str = Field(min_length=1)
    category: str
    hook: str
    stake: str
    card: str
    payoff: str
    amount_display: str = Field(min_length=1)
    places: list[Place] = Field(min_length=2, max_length=5)
    facts: list[Fact] = Field(min_length=4, max_length=12)
    # Optional written script. When present, these scenes are the episode. The fallback path never invents filler.
    script: list[ScriptLine] = Field(default_factory=list)

    @field_validator("category")
    @classmethod
    def _cat(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in ("history", "modern", "sports"):
            raise ValueError("category must be history, modern, or sports")
        return v

    @field_validator("title")
    @classmethod
    def _title(cls, v: str) -> str:
        v = " ".join(v.split())
        if not _TITLE.match(v):
            raise ValueError("title must be a How/Why question ending in ?")
        return v

    @field_validator("hook", "stake", "card", "payoff", "amount_display")
    @classmethod
    def _line(cls, v: str) -> str:
        return " ".join(v.split())

    @model_validator(mode="after")
    def _shape(self):
        if len(_HOOK.findall(self.hook)) != 1 or not _HOOK.match(self.hook):
            raise ValueError("hook must start with How or Why")
        if len(self.hook.split()) > 7:
            raise ValueError("hook must be 7 words or fewer so the open can cut three times in 10 seconds")
        if len(self.stake.split()) > 8:
            raise ValueError("stake must be 8 words or fewer")
        if not (2 <= len(self.card.split()) <= 6):
            raise ValueError("card must be 2 to 6 words")
        ids = [p.id for p in self.places]
        if len(set(ids)) != len(ids):
            raise ValueError("places has a duplicate id")
        known = set(ids)
        for f in self.facts:
            if f.place and f.place not in known:
                raise ValueError(f"fact place '{f.place}' is not in places")
        if self.script:
            if self.script[0].kind != "hook" or self.script[-1].kind != "take":
                raise ValueError("a written script opens on a hook and ends on a take")
            for s in self.script:
                if s.place not in known:
                    raise ValueError(f"script place '{s.place}' is not in places")
        # Every number on screen or in the spoken frame has to already be in a sourced fact.
        allowed = _nums(" ".join(f.text for f in self.facts))
        for label, text in (("title", self.title), ("card", self.card), ("amount", self.amount_display),
                            ("hook", self.hook), ("stake", self.stake), ("payoff", self.payoff)):
            extra = _nums(text) - allowed
            if extra:
                raise ValueError(f"{label} has numbers that are not in the facts: {sorted(extra)}")
        for s in self.script:
            extra = _nums(s.narration) - allowed
            if extra:
                raise ValueError(f"script line has numbers that are not in the facts: {sorted(extra)}")
        return self


def _blob(topic: Topic) -> str:
    return " ".join([
        topic.title, topic.hook, topic.stake, topic.card, topic.payoff, topic.amount_display,
        *[p.name for p in topic.places],
        *[f.text for f in topic.facts],
    ])


def _nums(text: str) -> set[str]:
    return set(_NUM.findall((text or "").replace(",", "")))


def settings(cfg) -> dict:
    """Enabled flag, start date, one-a-day cap, and the midday slots. The money_map block wins."""
    block = (cfg or {}).get("money_map") or ((cfg or {}).get("writer") or {}).get("money_map") or {}
    posting = (cfg or {}).get("posting") or {}
    start = block.get("start") or START
    if isinstance(start, datetime):
        start = start.date()
    elif isinstance(start, str):
        start = date.fromisoformat(start)
    per = block.get("per_day", posting.get("money_map_per_day", PER_DAY))
    per = int(per if per not in (None, "") else PER_DAY)
    tt = posting.get("time_test") or {}
    return {
        "enabled": bool(block.get("enabled", True)),
        "start": start,
        "per_day": per if per > 0 else None,
        "slots_et": list(block.get("slots_et") or posting.get("money_map_slots") or DEFAULT_SLOTS_ET),
        "slots_cr": list(block.get("slots_cr") or tt.get("money_map") or DEFAULT_SLOTS_CR),
        "timezone_cr": tt.get("timezone") or "America/Costa_Rica",
    }


def due(cfg, today: date | None = None) -> bool:
    """True on every day from the start date (2026-12-14) while the format is enabled. Not before."""
    s = settings(cfg)
    if not s["enabled"]:
        return False
    today = today or date.today()
    return today >= s["start"]


def scene_seconds(narration: str) -> float:
    """Same estimate as video/src/timing.ts, so a silent preview and the tests share a length."""
    words = len((narration or "").split())
    return max(2.5, words / WPS) + PAD


def episode_seconds(scenes: list[dict]) -> float:
    frames = sum(round(scene_seconds(s["narration"]) * FPS) for s in scenes)
    frames += round(TAIL * FPS)
    return frames / FPS


def scene_starts(scenes: list[dict]) -> list[float]:
    frames = 0
    out = []
    for s in scenes:
        out.append(frames / FPS)
        frames += round(scene_seconds(s["narration"]) * FPS)
    return out


def visual_changes_before(scenes: list[dict], limit: float = OPEN_LIMIT) -> int:
    """How many new scenes begin after the first frame and before `limit` seconds.

    Each scene is a different card and camera in MoneyMap.tsx, so a new scene is a visual change.
    """
    return sum(1 for t in scene_starts(scenes)[1:] if t < limit)


def rotation(topics: list[Topic]) -> list[Topic]:
    """Catalog order with sports dropped onto SPORTS_INDEXES, so a daily run mixes them in."""
    sports = [t for t in topics if t.category == "sports"]
    other = [t for t in topics if t.category != "sports"]
    slots = set(SPORTS_INDEXES)
    si = oi = 0
    out: list[Topic] = []
    for i in range(len(topics)):
        if i in slots and si < len(sports):
            out.append(sports[si])
            si += 1
        elif oi < len(other):
            out.append(other[oi])
            oi += 1
        elif si < len(sports):
            out.append(sports[si])
            si += 1
    return out


def _norm_line(s: str) -> str:
    s = (s or "").lower().replace(".", " ")
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _mask_places(s: str, names: list[str]) -> str:
    """Swap place names for PLACE so 'from A to B' and 'from B to A' compare as the same template."""
    out = f" {_norm_line(s)} "
    for name in sorted(names, key=len, reverse=True):
        n = _norm_line(name)
        if n:
            out = out.replace(f" {n} ", " PLACE ")
    return re.sub(r"\s+", " ", out).strip()


def lines_too_alike(a: str, b: str, names: list[str] | None = None) -> bool:
    """True when two scene lines are the same sentence, or the same template with the places rotated."""
    na, nb = _norm_line(a), _norm_line(b)
    if not na or not nb:
        return False
    if na == nb:
        return True
    names = names or []
    if _mask_places(a, names) == _mask_places(b, names) and "PLACE" in _mask_places(a, names):
        return True
    ta, tb = set(na.split()), set(nb.split())
    if min(len(ta), len(tb)) >= 8 and len(ta | tb):
        if len(ta & tb) / len(ta | tb) >= 0.8:
            return True
    return False


def repeated_pair(lines: list[str], names: list[str] | None = None) -> tuple[str, str] | None:
    for i, a in enumerate(lines):
        for b in lines[i + 1:]:
            if lines_too_alike(a, b, names):
                return a, b
    return None


def build_scenes(topic: Topic) -> list[dict]:
    """Scenes from the written script, or one scene per sourced fact. Never pads with rotating place lines."""
    if topic.script:
        return [{"kind": s.kind, "place": s.place, "narration": s.narration} for s in topic.script]
    home = topic.places[0]
    scenes = [{"kind": "hook", "place": home.id, "narration": topic.hook}]
    if topic.stake:
        scenes.append({"kind": "deal", "place": home.id, "narration": topic.stake})
    for fact in topic.facts:
        scenes.append({"kind": "map", "place": fact.place or home.id, "narration": fact.text})
    scenes.append({"kind": "take", "place": topic.places[-1].id, "narration": topic.payoff})
    return scenes


def allowed_lines(topic: Topic) -> set[str]:
    if topic.script:
        return {s.narration for s in topic.script}
    return {topic.hook, topic.stake, topic.payoff, *[f.text for f in topic.facts]}


def check_script(ep: dict, topic: Topic) -> None:
    """Refuse a script that adds a number, repeats a line, or pads with rotating place filler.

    A written script is held to 75-90 seconds and three opening cuts. The fallback path speaks each
    sourced fact once and stops, even when that is shorter than 75 seconds.
    """
    from .write import META
    allowed = allowed_lines(topic)
    known = _nums(" ".join(f.text for f in topic.facts))
    names = [p.name for p in topic.places]
    narrations = [s["narration"] for s in ep["scenes"]]
    pair = repeated_pair(narrations, names)
    if pair:
        raise ValueError(f"script repeats a line: {pair[0]} || {pair[1]}")
    for line in narrations:
        if re.search(r"\bpins run\b", line, re.I):
            raise ValueError(f"script uses place-rotation filler: {line}")
        if line not in allowed:
            raise ValueError(f"narration is not in the topic file: {line}")
        if META.search(line):
            raise ValueError(f"narration talks about its source: {line}")
        extra = _nums(line) - known
        if extra:
            raise ValueError(f"narration adds numbers that are not in the facts: {sorted(extra)}")
    seconds = episode_seconds(ep["scenes"])
    if topic.script:
        if not (TARGET_LO <= seconds <= TARGET_HI):
            raise ValueError(f"money map script is {seconds:.1f}s; it must be {TARGET_LO}-{TARGET_HI}s")
        if visual_changes_before(ep["scenes"]) < 3:
            raise ValueError("the first 10 seconds need at least 3 visual changes")
    elif seconds > TARGET_HI:
        raise ValueError(f"money map script is {seconds:.1f}s; it must be at most {TARGET_HI}s")
    if not ep["headline"].endswith("?") or not ep["headline"].startswith(("How", "Why")):
        raise ValueError("puzzle title must be a How/Why question")


def _source(topic: Topic) -> dict:
    url = topic.facts[0].source_url
    host = urlparse(url).netloc.removeprefix("www.")
    return {"name": host, "url": url, "title": topic.title}


def hashtags(topic: Topic) -> list[str]:
    return ["#moneymap", f"#{topic.category}", "#capitalmap"]


def build_episode(topic: Topic, today: date) -> tuple[dict, dict]:
    scenes = build_scenes(topic)
    home = topic.places[0]
    take = scenes[-1]["narration"]
    investors = [{
        "name": p.name,
        "lead": i == 0,
        "city": {"name": p.name, "lat": p.lat, "lon": p.lon},
    } for i, p in enumerate(topic.places)]
    places = [{"id": p.id, "name": p.name, "lat": p.lat, "lon": p.lon} for p in topic.places]
    facts = [{"text": f.text, "source_url": f.source_url, "place": f.place} for f in topic.facts]
    description = " ".join([topic.title, *[f.text for f in topic.facts]])
    ep = {
        "id": f"{today.isoformat()}-money-map-{topic.id}",
        "format": FORMAT,
        "test_format": TEST_FORMAT,
        "date": f"{today:%b} {today.day}, {today:%Y}",
        "series": SERIES,
        "kicker": f"{topic.category.upper()} · MONEY MAP",
        "headline": topic.title,
        "hookText": topic.card,
        "card": topic.card,
        "category": topic.category,
        "topic_id": topic.id,
        "amountDisplay": topic.amount_display,
        "company": {
            "name": topic.card,
            "what": topic.title,
            "city": {"name": home.name, "lat": home.lat, "lon": home.lon},
        },
        "deal": {"amount": topic.amount_display, "amountValue": 0, "round": topic.category},
        "investors": investors,
        "places": places,
        "facts": facts,
        "hashtags": hashtags(topic),
        "take": take,
        "allowed_lines": [s["narration"] for s in scenes],
        "question": "",
        "youtube": {"title": topic.title[:100], "description": description},
        "source": _source(topic),
        "scenes": scenes,
    }
    review = {
        "status": "draft",
        "format": FORMAT,
        "test_format": TEST_FORMAT,
        "pick_reason": f"money map topic {topic.id} ({topic.category}), from the curated list",
        "amount_evidence": topic.amount_display,
        "chart_evidence": [],
        "facts_to_check": [f"{f.text} ({f.source_url})" for f in topic.facts],
        "first_comment": "Which money deal should we map next?",
        "hashtags": ep["hashtags"],
    }
    check_script(ep, topic)
    return ep, review


def caption_for(ep: dict) -> str:
    """Opens with the marker so stats can tag format=money_map. The title is the puzzle question."""
    lines = [f"{MARKER}: {ep['headline']}", ""]
    for fact in ep.get("facts") or []:
        lines.append(fact["text"])
    lines += ["", ep.get("take") or "", "", " ".join(ep.get("hashtags") or [])]
    return "\n".join(lines).strip() + "\n"


def youtube_text(ep: dict) -> str:
    body = ep.get("youtube", {}).get("description") or ep["headline"]
    sources = "\n".join(f"- {f['source_url']}" for f in ep.get("facts") or [])
    return f"{MARKER}: {body}\n\nSources:\n{sources}\n\n{' '.join(ep.get('hashtags') or [])}\n"


def digest_lines(n: int, ep: dict, rv: dict) -> list[str]:
    seconds = round(episode_seconds(ep["scenes"]))
    lines = [
        f"## {n}. {MARKER}: {ep['headline']} ({ep.get('category', '')}, ~{seconds}s)",
        "Format: `money_map`. test_format=money_map. Approve it with the other numbers. "
        "Nothing posts until you do. It counts toward the daily video cap.",
        "",
        f"> **On screen:** {ep.get('hookText', '')}",
        f"> **Hook:** {ep['scenes'][0]['narration']}",
        f"> **Payoff:** {ep['take']}",
        f"> **Hashtags:** {' '.join(ep['hashtags'])}",
        "",
        "**Facts, each from the topic file:**",
    ]
    for fact in ep.get("facts") or []:
        lines.append(f"- {fact['text']} ([source]({fact['source_url']}))")
    lines += ["", "**Check:**"]
    lines += [f"- {x}" for x in rv.get("facts_to_check") or []]
    if rv.get("first_comment"):
        lines += ["", f"> **Your first comment:** {rv['first_comment']}"]
    lines += ["", "<details><summary>Full script</summary>", ""]
    lines += [f"**{s['kind'].upper()}:** {s['narration']}  " for s in ep["scenes"]]
    lines += ["", "</details>", ""]
    return lines


def looks_historic(path: str | Path) -> bool:
    """True when a briefs/ file is a historic deal (one topic or a topics list), not a customer brief."""
    from .brief import resolve
    p = resolve(path)
    try:
        raw = _read(p)
    except (json.JSONDecodeError, yaml.YAMLError, OSError):
        return False
    return is_historic_payload(raw)


def is_historic_payload(raw) -> bool:
    if not isinstance(raw, dict):
        return False
    if str(raw.get("type") or "").lower() in ("historic", "money_map", "money-map"):
        return True
    topics = raw.get("topics")
    return isinstance(topics, list) and bool(topics) and isinstance(topics[0], dict) and "places" in topics[0] and "facts" in topics[0]


def _read(path: Path):
    text = path.read_text()
    if path.suffix.lower() == ".json":
        return json.loads(text)
    return yaml.safe_load(text)


def load_topics(path: str | Path | None = None) -> list[Topic]:
    """A catalog (`topics:`) or one historic brief. Raises SystemExit with every problem, like the customer loader."""
    from .brief import resolve
    p = Path(path) if path else HERE / "money_map_topics.yaml"
    if path:
        p = resolve(p)
    elif not p.is_file():
        raise SystemExit(f"topic file not found: {p}")
    try:
        raw = _read(p)
    except (json.JSONDecodeError, yaml.YAMLError) as e:
        raise SystemExit(f"{p}: not valid {'JSON' if p.suffix.lower() == '.json' else 'YAML'}: {e}")
    if isinstance(raw, dict) and isinstance(raw.get("topics"), list):
        rows = raw["topics"]
    elif isinstance(raw, dict) and is_historic_payload(raw):
        rows = [raw]
    elif isinstance(raw, list):
        rows = raw
    else:
        raise SystemExit(f"{p}: expected a historic brief or a topics list")
    out = []
    problems = []
    seen = set()
    for i, row in enumerate(rows):
        row = dict(row)
        row.pop("type", None)
        try:
            topic = Topic.model_validate(row)
        except ValidationError as e:
            for err in e.errors():
                loc = ".".join(str(x) for x in (i, *err["loc"]))
                problems.append(f"  - {loc}: {err['msg']}")
            continue
        if topic.id in seen:
            problems.append(f"  - {i}.id: duplicate topic id {topic.id}")
        seen.add(topic.id)
        out.append(topic)
    if problems:
        raise SystemExit(f"{p}: historic brief is not valid:\n" + "\n".join(problems))
    if not out:
        raise SystemExit(f"{p}: no topics")
    return out


def load_catalog() -> list[Topic]:
    topics = load_topics(HERE / "money_map_topics.yaml")
    if len(topics) != 30:
        raise ValueError(f"money_map_topics.yaml must list exactly 30 topics, found {len(topics)}")
    return topics


def used_ids(cfg) -> set[str]:
    """Topic ids already drafted or scheduled, so the rotation does not repeat one."""
    found = set()
    drafts = cfg["work_dir"] / "drafts"
    if drafts.is_dir():
        for p in drafts.glob("*-money-map-*.json"):
            try:
                ep = json.loads(p.read_text()).get("episode") or {}
            except json.JSONDecodeError:
                continue
            if ep.get("topic_id"):
                found.add(ep["topic_id"])
            else:
                found.add(p.stem.split("-money-map-", 1)[-1])
    ledger = cfg["work_dir"] / "ledger.csv"
    if ledger.is_file():
        for line in ledger.read_text().splitlines()[1:]:
            ep_id = line.split(",", 2)[1] if line.count(",") >= 1 else ""
            # episode is the second column. Quoted values are not used for these ids.
            ep_id = ep_id.strip().strip('"')
            if "-money-map-" in ep_id:
                found.add(ep_id.split("-money-map-", 1)[-1])
    return found


def next_topic(topics: list[Topic], used: set[str]) -> Topic | None:
    for topic in rotation(topics):
        if topic.id not in used:
            return topic
    return None


def _today_drafts(cfg, today: date) -> list[dict]:
    folder = cfg["work_dir"] / "drafts"
    if not folder.is_dir():
        return []
    out = []
    for p in sorted(folder.glob(f"{today.isoformat()}-money-map-*.json")):
        try:
            out.append(json.loads(p.read_text()))
        except json.JSONDecodeError:
            continue
    return out


def _save(cfg, ep: dict, review: dict) -> None:
    from . import write
    write.save_draft(cfg, ep, review)
    _j, md = write.draft_paths(cfg, ep["id"])
    if md.is_file():
        text = md.read_text().replace(" · **over 58s: trim it**", " · Money Map target 75-90s")
        md.write_text(text)


def draft(cfg, log=print, today: date | None = None, topic: Topic | None = None):
    """Write today's Money Map draft, or None before the start date, when one already exists, or when the list is used up."""
    today = today or date.today()
    if topic is None and not due(cfg, today):
        log(f"  money map: not scheduled yet (starts {settings(cfg)['start'].isoformat()})")
        return None
    existing = _today_drafts(cfg, today)
    if existing and (topic is None or existing[0]["episode"].get("topic_id") != topic.id):
        ep = existing[0]["episode"]
        log(f"  money map: {today.isoformat()} already has {ep['id']}")
        return ep if existing[0]["review"].get("status") == "draft" and topic is None else None
    topics = load_catalog() if topic is None else [topic]
    if topic is None:
        chosen = next_topic(topics, used_ids(cfg))
        if not chosen:
            log("  money map: every curated topic has already been used")
            return None
    else:
        chosen = topic
        if chosen.id in used_ids(cfg):
            log(f"  money map: {chosen.id} has already been used")
            return None
    ep, review = build_episode(chosen, today)
    from . import write
    path = write.draft_paths(cfg, ep["id"])[0]
    if path.exists():
        old = write.load_draft(cfg, ep["id"])
        if old["review"].get("status") in ("approved", "posted"):
            log(f"  money map: {ep['id']} is already {old['review']['status']}")
            return None
    _save(cfg, ep, review)
    log(f"script {chosen.id}:")
    for s in ep["scenes"]:
        log(f"  {s['kind'].upper()}: {s['narration']}")
    return ep


def publish(cfg, ep: dict, video, first_comment: str, log, schedule, live_count: int) -> None:
    """Schedule an approved Money Map video. With no Postiz key, the caption is printed and nothing is sent."""
    from . import captions as cta
    from .investor_map import guard_public
    posting = cfg["posting"]
    s = settings(cfg)
    social, yt = caption_for(ep), youtube_text(ep)
    guard_public(posting, ep, social, yt, first_comment or "")
    social, variant = cta.apply(posting, social, live_count)
    yt, _ = cta.apply(posting, yt, live_count)
    if not posting.get("api_key"):
        log(social)
        log(f"  youtube description:\n{yt}")
        return
    c = cta.settings(posting)
    comments = {n: first_comment for n in c["first_comment_platforms"]} if first_comment and c["enabled"] else None
    schedule(cfg, ep["id"], [video], social, ep["youtube"]["title"][:100], s["slots_et"], ep.get("card") or "Money Map",
             extra={"format": FORMAT, "cta": variant}, comments=comments)


def produce(cfg, draft_obj: dict, log=print, silent: bool = False):
    """Narrate (unless silent) and render the MoneyMap composition. Does not post."""
    from .render import render
    from . import write
    ep = draft_obj["episode"]
    topic = _topic_for_episode(ep)
    check_script(ep, topic)
    bad = [s for sc in ep["scenes"] for s in re.split(r"(?<=[.!?])\s+", sc["narration"]) if write.META.search(s)]
    if bad:
        raise SystemExit(f"{ep['id']} not made: {bad}")
    if silent:
        ep = {**ep, "scenes": [{k: v for k, v in s.items() if k not in ("audio", "words", "durationSec")} for s in ep["scenes"]]}
    else:
        from .tts import narrate
        ep = narrate(cfg, ep, log)
    video = render(cfg, ep, log)
    return ep, video


def tts_requests(ep: dict, voice: dict | None = None) -> list[dict]:
    """The ElevenLabs with-timestamps bodies narrate() would send, one per scene. No network."""
    from .tts import spoken
    voice = voice or {}
    narrations = [spoken(s["narration"]) for s in ep["scenes"]]
    settings = {
        "stability": float(voice.get("stability", 0.65)),
        "similarity_boost": 0.75,
        "speed": float(voice.get("speed", 1.12)),
    }
    model = voice.get("model_id", "eleven_multilingual_v2")
    out = []
    for i, text in enumerate(narrations):
        out.append({
            "index": i,
            "kind": ep["scenes"][i]["kind"],
            "place": ep["scenes"][i].get("place"),
            "chars": len(text),
            "request": {
                "text": text,
                "model_id": model,
                "voice_settings": settings,
                "previous_text": " ".join(narrations[:i])[-500:] or None,
                "next_text": " ".join(narrations[i + 1:])[:500] or None,
            },
        })
    return out


def attach_scene_audio(scene: dict, payload: dict, audio_rel: str) -> dict:
    """Apply an ElevenLabs with-timestamps response to one scene. Does not call the API or edit the mp3."""
    from .tts import words_from_alignment
    alignment = payload.get("alignment") or payload
    words = words_from_alignment({
        "characters": alignment.get("characters") or [],
        "character_start_times_seconds": alignment.get("character_start_times_seconds") or [],
        "character_end_times_seconds": alignment.get("character_end_times_seconds") or [],
    })
    scene["audio"] = audio_rel
    if not words:
        raise ValueError("alignment has no words")
    lead = max(0.0, words[0]["start"] - 0.08)
    scene["audioOffsetSec"] = round(lead, 3)
    scene["words"] = [{**w, "start": round(w["start"] - lead, 3), "end": round(w["end"] - lead, 3)} for w in words]
    scene["durationSec"] = round(words[-1]["end"] - lead + 0.15, 3)
    return scene


def _topic_for_episode(ep: dict) -> Topic:
    """Rebuild the topic constraint from the episode when the draft is rendered later.

    The saved facts, title, hook, stake and payoff are the allowed lines. Place-name cuts
    still have to match the saved places.
    """
    places = ep.get("places") or []
    facts = ep.get("facts") or []
    hook = next(s["narration"] for s in ep["scenes"] if s["kind"] == "hook")
    stake = next((s["narration"] for s in ep["scenes"] if s["kind"] == "deal"), hook)
    payoff = ep.get("take") or ep["scenes"][-1]["narration"]
    home = places[0]["id"] if places else "place"
    saved = ep.get("allowed_lines") or []
    script = [{"kind": "map", "place": home, "narration": line} for line in saved]
    if script:
        script[0]["kind"] = "hook"
        script[-1]["kind"] = "take"
    raw = {
        "id": ep.get("topic_id") or ep["id"].split("-money-map-", 1)[-1],
        "title": ep["headline"],
        "category": ep.get("category") or "history",
        "hook": hook,
        "stake": stake,
        "card": ep.get("card") or ep.get("hookText") or "MONEY MAP",
        "payoff": payoff,
        "amount_display": ep.get("amountDisplay") or ep["deal"]["amount"],
        "places": [{"id": p["id"], "name": p["name"], "lat": p["lat"], "lon": p["lon"]} for p in places],
        "facts": [{"text": f["text"], "source_url": f["source_url"], "place": f.get("place") or ""} for f in facts],
        "script": script,
    }
    return Topic.model_validate(raw)
