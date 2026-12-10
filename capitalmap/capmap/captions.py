"""Caption extras for the growth push: a rotating comment-bait line (and later the paid-video offer).

Kept out of write.py/roundup.py on purpose: those files trigger the paid preview run on a pull request.
"""
import re

# Share and save lines. Rotated one step per scheduled video; the ledger's `cta` column records which.
# No comment bait, no yes/no prompt, and no price of this service.
DEFAULT_VARIANTS = [
    "Send this to a founder who is raising.",
    "Save this for the next round you watch.",
    "Send this to someone who follows the checks.",
    "Save this. The last line answers the first.",
    "Send this to a founder in the same sector.",
]


def settings(posting: dict) -> dict:
    c = posting.get("cta") or {}
    return {
        "enabled": c.get("enabled", False),
        "variants": [v for v in (c.get("variants") or DEFAULT_VARIANTS) if v and v.strip()],
        "offer": (c.get("offer") or "").strip(),
        "offer_link": (c.get("offer_link") or "").strip(),
        "first_comment_platforms": list(c.get("first_comment_platforms") or []),
    }


def pick(variants: list[str], k: int) -> tuple[int, str]:
    if not variants:
        return -1, ""
    i = k % len(variants)
    return i, variants[i].strip()


def closing_line(ep: dict | None) -> str:
    """The script's closing line, without a bolted-on yes/no prompt."""
    line = ((ep or {}).get("question") or "").strip()
    line = re.sub(r"\s*yes or no\??\s*$", "", line, flags=re.I).strip()
    return f"\n\n{line}" if line else ""


def offer_line(c: dict) -> str:
    """The paid-video line, only once there is somewhere to send people (offer_link set)."""
    if not c["offer"] or not c["offer_link"]:
        return ""
    return c["offer"].replace("{LINK}", c["offer_link"]) if "{LINK}" in c["offer"] else f"{c['offer']} {c['offer_link']}"


def with_lines(caption: str, lines: list[str]) -> str:
    """Insert lines before the trailing hashtag block (or at the end when there is none)."""
    lines = [l.strip() for l in lines if l and l.strip()]
    if not lines:
        return caption
    block = "\n\n".join(lines)
    m = re.search(r"\n\n(#\S+(?:\s+#\S+)*)\s*$", caption)
    if m:
        return caption[: m.start()] + "\n\n" + block + "\n\n" + m.group(1)
    return caption.rstrip() + "\n\n" + block


GENERIC_TAGS = {"#startups", "#funding", "#tech", "#vc", "#venturecapital"}


def post_title(ep: dict) -> str:
    """How/Why title for the post. The puzzle is the title; the emoji is the template, not a hype word in the script."""
    from .story import curiosity_title
    base = curiosity_title(ep).rstrip("?").rstrip("…").rstrip()
    return f"{base}… 🤯"[:110]


def topic_hashtags(ep: dict) -> list[str]:
    """Four or five tags from this deal: company, lead investor, sector, city, round. No generic filler."""
    from .story import sector_name, tagify
    tags: list[str] = []

    def add(raw: str) -> None:
        tag = tagify(raw) if raw and not str(raw).startswith("#") else (raw or "")
        if not tag or tag.lower() in GENERIC_TAGS or tag.lower() in {t.lower() for t in tags}:
            return
        tags.append(tag)

    company = ep.get("company") or {}
    add(company.get("name") or "")
    for inv in ep.get("investors") or []:
        if inv.get("lead"):
            add(inv.get("name") or "")
    add(sector_name(ep))
    add((company.get("city") or {}).get("name") or "")
    deal = ep.get("deal") or {}
    round_name = (deal.get("round") or "").strip()
    if round_name and round_name.lower() not in {"funding", "round", "funding round", "venture round", "undisclosed"}:
        add(round_name)
    return tags[:5]


def side_prompt(ep: dict) -> str:
    """A pick-a-side comment prompt. The two sides are names from the episode, not a yes/no and not a price."""
    company = ((ep.get("company") or {}).get("name") or "").strip()
    leads = [i.get("name") for i in (ep.get("investors") or []) if i.get("lead") and i.get("name")]
    if leads and company:
        return f"Team {leads[0]} or Team {company}?"
    if company:
        return f"Team {company} or the rest of the field?"
    return "Which side are you on?"


def apply(posting: dict, caption: str, k: int) -> tuple[str, str]:
    """(caption with the CTA lines, ledger value 'variant index' or '')."""
    c = settings(posting)
    if not c["enabled"]:
        return caption, ""
    i, line = pick(c["variants"], k)
    return with_lines(caption, [line, offer_line(c)]), (str(i) if i >= 0 else "")
