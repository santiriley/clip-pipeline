"""Customer deal mode: a paying founder's brief replaces the daily news pick and renders the same deal video.

A brief is a small YAML or JSON file (see briefs/example.yaml). It is validated here, turned into the writer's
source text, written by the same Claude writer and STYLE as the daily deal video, laid out with the same
`assemble` step, and rendered with the same CapitalMap template. Differences from the daily path:

- No news pick, no article fetch: the brief is the only fact source.
- Draft ids start with "customer-", so they never show in the daily issue (which lists `YYYY-MM-DD-*` drafts),
  never count as "covered", and `make` refuses them (it would schedule a public post).
- Nothing is sent to Postiz unless posting is asked for explicitly (`--post`); the MP4 is for delivery.

Validation needs only pydantic and PyYAML, so `python -m capmap customer validate` runs without any API keys.
"""
from __future__ import annotations

import json
import re
import shutil
from datetime import date as Date
from pathlib import Path

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

HERE = Path(__file__).resolve().parent.parent  # capitalmap/
LOGO_EXT = {".png", ".jpg", ".jpeg", ".webp", ".svg"}
MAX_INVESTORS = 5  # the map draws at most five investor arcs
AMOUNT = re.compile(r"^\s*(US\$|USD\s*|\$|€|EUR\s*|£|GBP\s*)?\s*(\d+(?:[.,]\d+)?)\s*(k|thousand|m|mm|million|b|bn|billion)?\s*$", re.I)
SCALE = {"k": 0.001, "thousand": 0.001, "m": 1, "mm": 1, "million": 1, "b": 1000, "bn": 1000, "billion": 1000}

CUSTOMER_RULES = """
This is a CUSTOMER EPISODE: the company itself ordered this video about its own funding round and supplied the
founder brief below. Same voice, length (130 to 150 words), structure and accuracy rules as the deal videos, with
these changes:
- The founder brief is your only source text. Every number, name, date and city comes from it, except an investor's
  headquarters city, which you may take from general knowledge and must flag (city_from_knowledge true).
- Lead with the company's own story: the hook names the company, or a famous investor from the brief if there is
  one, plus what it does or what is at stake. Never scene-set.
- Accurate and confident, never negative: no risks, doubts, criticism or comparisons that make the company look
  small. No hype words either; the brand's credibility is what the customer is paying for.
- The take argues why this market matters now, ending on a yes/no question anyone can answer in one word.
  Never a verdict on the round or price.
- Never mention the brief, the founder supplying facts, payment, sponsorship or that this is an ad.
- usable is true unless the brief is too thin for 130 words of substance; then false with a skip_reason saying
  what facts are missing.
"""


class Location(BaseModel):
    model_config = ConfigDict(extra="forbid")
    city: str = Field(min_length=1, description="HQ city as people say it, e.g. 'Austin' or 'Cambridge, UK'")
    country: str = Field(min_length=2, description="ISO code or country name, e.g. 'US', 'GB', 'France'")
    lat: float | None = Field(default=None, ge=-90, le=90, description="Optional: pins the globe when the city is ambiguous")
    lon: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def _both_or_neither(self):
        if (self.lat is None) != (self.lon is None):
            raise ValueError("give both lat and lon, or neither")
        return self


class Investor(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1)
    lead: bool = False
    city: str = Field(default="", description="Optional HQ city; the writer fills (and flags) it if empty")
    country: str = ""


class Round(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stage: str = Field(min_length=1, description="e.g. 'Seed', 'Series A', 'Growth round'")
    amount: str = Field(min_length=1, description="e.g. '$25M', '$1.2B', '$750K', '25 million'")
    amount_usd_millions: float | None = Field(default=None, gt=0, description="Required for non-USD amounts")
    valuation: str = ""

    @model_validator(mode="after")
    def _amount(self):
        m = AMOUNT.match(self.amount)
        if not m:
            raise ValueError(f"amount '{self.amount}' not understood: write it like '$25M', '$1.2B' or '$750K'")
        cur = (m[1] or "$").strip().upper()
        if cur not in ("$", "US$", "USD") and self.amount_usd_millions is None:
            raise ValueError(f"amount '{self.amount}' is not in US dollars: add amount_usd_millions too")
        if self.amount_usd_millions is None:
            num = float(m[2].replace(",", "."))
            scale = SCALE[(m[3] or "").lower()] if m[3] else (1e-6 if num >= 10_000 else None)
            if scale is None:
                raise ValueError(f"amount '{self.amount}' needs a unit: K, M or B (e.g. '$25M')")
            self.amount_usd_millions = round(num * scale, 4)
        return self

    def display(self) -> str:
        """'$25M', '$1.2B', '$750K' for the on-screen card (the brief's own text for non-USD amounts)."""
        m = AMOUNT.match(self.amount)
        if m and (m[1] or "$").strip().upper() not in ("$", "US$", "USD"):
            return self.amount.strip()
        v = self.amount_usd_millions or 0
        if v >= 1000:
            return f"${v / 1000:g}B"
        if v >= 1:
            return f"${v:g}M"
        return f"${v * 1000:g}K"


class Company(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1)
    what: str = Field(default="", max_length=80, description="What it does, under 10 words (the writer drafts one if empty)")
    website: str = ""
    hq: Location
    logo: str = Field(default="", description="https:// URL, or a file path relative to the brief or capitalmap/")

    @field_validator("website")
    @classmethod
    def _site(cls, v: str) -> str:
        v = v.strip()
        if v and not re.match(r"^(https?://)?[\w.-]+\.[a-z]{2,}(/\S*)?$", v, re.I):
            raise ValueError(f"website '{v}' doesn't look like a domain or URL")
        return v


class Brief(BaseModel):
    model_config = ConfigDict(extra="forbid")
    company: Company
    round: Round
    investors: list[Investor] = Field(min_length=1)
    key_facts: list[str] = Field(min_length=1, max_length=12, description="Plain sentences the script may use")
    date: Date | None = Field(default=None, description="Announcement date, YYYY-MM-DD")
    announcement_url: str = Field(default="", description="Press release or article: the on-screen source card")
    order_id: str = Field(default="", description="Internal reference; never shown in the video")

    @field_validator("key_facts")
    @classmethod
    def _facts(cls, v: list[str]) -> list[str]:
        v = [f.strip() for f in v]
        if any(not f for f in v):
            raise ValueError("key_facts has an empty line")
        long = [f[:40] for f in v if len(f) > 400]
        if long:
            raise ValueError(f"key_facts lines must be under 400 characters: {long}")
        return v

    @field_validator("announcement_url")
    @classmethod
    def _url(cls, v: str) -> str:
        v = v.strip()
        if v and not re.match(r"^https?://\S+$", v):
            raise ValueError("announcement_url must start with http:// or https://")
        return v

    @model_validator(mode="after")
    def _investors(self):
        if len(self.investors) > MAX_INVESTORS:
            raise ValueError(f"at most {MAX_INVESTORS} investors (the map draws five arcs): keep the leads and best-known names")
        names = [i.name.strip().lower() for i in self.investors]
        if len(set(names)) != len(names):
            raise ValueError("investors has a duplicate name")
        return self

    def warnings(self) -> list[str]:
        out = []
        if not any(i.lead for i in self.investors):
            out.append(f"no investor marked lead: {self.investors[0].name} will be treated as the lead")
        if not self.company.website and not self.announcement_url:
            out.append("no website or announcement_url: the video has no source card or company logo lookup")
        if not self.company.logo:
            out.append("no logo: it is taken from the website's icon if one is found")
        if sum(len(f.split()) for f in self.key_facts) < 40:
            out.append("key_facts are thin (under 40 words): the writer may not reach 130 words of substance")
        return out


def load(path: str | Path) -> tuple[Brief, Path]:
    """Parse and validate a brief file. Raises SystemExit with every problem listed, for the CLI and the workflow."""
    p = resolve(path)
    try:
        raw = json.loads(p.read_text()) if p.suffix.lower() == ".json" else yaml.safe_load(p.read_text())
    except (json.JSONDecodeError, yaml.YAMLError) as e:
        raise SystemExit(f"{p}: not valid {'JSON' if p.suffix.lower() == '.json' else 'YAML'}: {e}")
    if not isinstance(raw, dict):
        raise SystemExit(f"{p}: expected a mapping at the top level (company, round, investors, key_facts)")
    try:
        b = Brief.model_validate(raw)
    except ValidationError as e:
        lines = [f"  - {'.'.join(str(x) for x in err['loc']) or 'brief'}: {err['msg']}" for err in e.errors()]
        raise SystemExit(f"{p}: brief is not valid:\n" + "\n".join(lines))
    logo = b.company.logo.strip()
    if logo and not logo.startswith(("http://", "https://")):
        f = _local(logo, p)
        if not f:
            raise SystemExit(f"{p}: company.logo '{logo}' is not a URL and no such file next to the brief or under capitalmap/")
        if f.suffix.lower() not in LOGO_EXT:
            raise SystemExit(f"{p}: company.logo must be one of {', '.join(sorted(LOGO_EXT))}")
    return b, p


def resolve(path: str | Path) -> Path:
    p = Path(path)
    for c in (p, HERE / p, HERE / "briefs" / p):
        if c.is_file():
            return c.resolve()
    raise SystemExit(f"brief not found: {path} (looked here, under capitalmap/ and capitalmap/briefs/)")


def _local(ref: str, brief_path: Path) -> Path | None:
    for c in (brief_path.parent / ref, HERE / ref):
        if c.is_file():
            return c.resolve()
    return None


def episode_id(brief_path: Path) -> str:
    """Stable across runs, so `customer render` finds the script `customer script` wrote: customer-<file stem>."""
    stem = re.sub(r"[^a-z0-9]+", "-", brief_path.stem.lower()).strip("-")[:48]
    return f"customer-{stem}"


def source_text(b: Brief) -> str:
    """The brief as the writer's only source text."""
    r = b.round
    lines = [
        "FOUNDER BRIEF (the only source text)",
        f"COMPANY: {b.company.name}" + (f" ({b.company.website})" if b.company.website else ""),
        *([f"WHAT IT DOES: {b.company.what}"] if b.company.what else []),
        f"HEADQUARTERS: {b.company.hq.city}, {b.company.hq.country}",
        f"ROUND: {r.stage}, {r.display()}" + (f" at a {r.valuation} valuation" if r.valuation else ""),
        *([f"ANNOUNCED: {b.date:%B} {b.date.day}, {b.date.year}"] if b.date else []),
        "INVESTORS:",
        *[f"- {i.name}" + (" (lead)" if i.lead else "") + (f", based in {i.city}" + (f", {i.country}" if i.country else "") if i.city else "")
          for i in b.investors],
        "KEY FACTS:",
        *[f"- {f}" for f in b.key_facts],
    ]
    return "\n".join(lines)


def apply_brief(d, b: Brief):
    """Pin every hard fact to the brief, whatever the writer returned: name, HQ, round, amount, investors."""
    from .write import CityRef, InvestorOut
    d.company_name = b.company.name
    d.company_city = CityRef(name=b.company.hq.city, country=b.company.hq.country)
    if b.company.what:
        d.company_what = b.company.what
    d.company_site = re.sub(r"^https?://", "", b.company.website).strip("/") if b.company.website else d.company_site
    d.round = b.round.stage
    d.amount_display = b.round.display()
    d.amount_usd_millions = b.round.amount_usd_millions
    d.amount_evidence = f"founder brief: {b.round.stage}, {b.round.amount}"
    d.valuation_display = b.round.valuation
    wrote = {i.name.strip().lower(): i for i in d.investors}
    has_lead = any(i.lead for i in b.investors)
    out = []
    for n, inv in enumerate(b.investors):
        w = wrote.get(inv.name.strip().lower())
        if inv.city:
            city, known = CityRef(name=inv.city, country=inv.country or (w.city.country if w else "")), False
        elif w:
            city, known = w.city, w.city_from_knowledge
        else:
            city, known = CityRef(name="", country=""), True
        out.append(InvestorOut(name=inv.name, lead=inv.lead or (not has_lead and n == 0), city=city, city_from_knowledge=known))
    d.investors = out
    return d


def write_script(cfg, b: Brief, brief_path: Path, log=print) -> dict | None:
    """Claude writes the episode from the brief (same STYLE and Draft schema as the daily writer), then `assemble`
    lays it out and saves drafts/customer-<stem>.json + .md for review. Costs one Claude call (two on a rewrite)."""
    from .write import STYLE, Draft, _client, meta_lines
    messages = [{"role": "user", "content": (
        "Write a Capital Map customer episode from this founder brief.\n\n" + source_text(b) + "\n\n"
        "Every fact must come from this brief. Leave chart_points empty unless the brief gives 3 or more comparable numbers.")}]
    for _ in range(2):
        msg = _client().messages.parse(
            model=cfg.get("writer", {}).get("model", "claude-opus-5-6"),
            max_tokens=16000,
            output_config={"effort": "high"},
            script=True,  # the narration itself: high effort in production
            system=STYLE + "\n" + CUSTOMER_RULES,
            messages=messages,
            output_format=Draft,
        )
        d = msg.parsed_output
        if msg.stop_reason == "refusal" or not d:
            log(f"  customer {b.company.name}: writer declined")
            return None
        if not d.usable:
            log(f"  customer {b.company.name}: writer says the brief is too thin ({d.skip_reason})")
            return None
        bad = meta_lines(d)
        if bad:
            log(f"  customer {b.company.name}: meta/AI lines in narration, rewriting: {bad}")
            messages = messages + [{"role": "assistant", "content": d.model_dump_json()},
                                   {"role": "user", "content": "These narration lines talk about the source or sound "
                                    "machine-written, and can't be voiced: " + " | ".join(bad) + ". Rewrite without them."}]
            continue
        return build_episode(cfg, b, brief_path, apply_brief(d, b), log)
    log(f"  customer {b.company.name}: narration still had meta lines after a rewrite")
    return None


def build_episode(cfg, b: Brief, brief_path: Path, d, log=print) -> dict | None:
    """The written draft as a saved customer episode (no Claude here, so tests can call it with a fixed Draft)."""
    from .write import assemble, load_draft, save_draft
    when = b.date or Date.today()
    url = b.announcement_url or (b.company.website if b.company.website.startswith("http")
                                 else f"https://{b.company.website}" if b.company.website else "")
    item = {"id": episode_id(brief_path), "source": _source_name(b), "url": url,
            "pick_reason": f"customer order{f' {b.order_id}' if b.order_id else ''}: {brief_path.name}"}
    ep = assemble(cfg, item, d, log, extra={
        "id": episode_id(brief_path),
        "date": f"{when:%b} {when.day}, {when.year}",
        "format": "deal",  # same CapitalMap composition as the daily deal video
        "customer": {"brief": brief_path.name, **({"order_id": b.order_id} if b.order_id else {})},
    })
    if not ep:
        return None
    if b.company.hq.lat is not None:
        ep["company"]["city"].update(lat=b.company.hq.lat, lon=b.company.hq.lon)
    if not url:
        ep["source"]["title"] = ep["headline"]
    rv = load_draft(cfg, ep["id"])["review"]
    rv["customer"] = True
    rv["facts_to_check"] = ["Customer video: confirm the script with the founder before rendering."] + rv["facts_to_check"]
    save_draft(cfg, ep, rv)
    return ep


def _source_name(b: Brief) -> str:
    if b.announcement_url:
        host = re.sub(r"^www\.", "", re.sub(r"^https?://([^/]+).*$", r"\1", b.announcement_url))
        return host
    return b.company.name


def attach_logo(cfg, ep: dict, b: Brief, brief_path: Path, log=print) -> dict:
    """The brief's logo wins over the website icon. Saved under video/public/episodes/<id>/ like every asset."""
    ref = b.company.logo.strip()
    if not ref:
        return ep
    public = Path(cfg["render"]["video_dir"]) / "public"
    folder = public / "episodes" / ep["id"]
    folder.mkdir(parents=True, exist_ok=True)
    if ref.startswith(("http://", "https://")):
        from .sourceshot import download
        p = download(cfg, ref, folder / "customer-logo")
        if not p:
            log(f"  logo URL didn't return an image, keeping the website icon: {ref}")
            return ep
    else:
        src = _local(ref, brief_path)
        p = folder / f"customer-logo{src.suffix.lower()}"
        shutil.copy2(src, p)
    ep["company"]["logo"] = p.relative_to(public).as_posix()
    log(f"  company logo from the brief: {ref}")
    return ep


def customer_caption(cfg, ep: dict) -> str:
    """Only used with --post: the deal caption plus a paid-partnership disclosure (required for paid content)."""
    from .captions import closing_line
    from .postiz import build_caption
    q = closing_line(ep)
    disclosure = cfg["posting"].get("customer_disclosure", "Paid partnership with {company}.").format(company=ep["company"]["name"])
    return build_caption(f"{disclosure} {ep['headline']}.{q}", cfg["posting"])

