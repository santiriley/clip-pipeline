"""Caption extras for the growth push: a rotating comment-bait line (and later the paid-video offer).

Kept out of write.py/roundup.py on purpose: those files trigger the paid preview run on a pull request.

Public lines are checked here before they are scheduled. A price of our service is refused.
A funding-round amount ($60M, €12M, $99M, $99,000) is not.
"""
import re

# Short, answerable, not salesy. Rotated one step per scheduled video; the ledger's `cta` column records which.
DEFAULT_VARIANTS = [
    "Who should we map next? Drop a startup below.",
    "Which round should we break down next? Comment it.",
    "Founders: comment your round and it could be our next map.",
    "Agree or disagree? Tell us why in the comments.",
    "Tag someone who should see where the money is going.",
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


class ServicePriceError(ValueError):
    """A caption, CTA, title, or on-screen line would publish a price of our service."""


# Sticker amounts and sales phrases. A K/M/B (or million/billion/thousand) suffix, a thousands
# comma, or a decimal other than .00 is a round figure ($99M, $99,000, $99.5M) and is allowed.
# posting.cta.service_price_patterns (or posting.service_price_patterns) adds regexes; it does not replace these.
DEFAULT_SERVICE_PRICE_PATTERNS = [
    r"(?i)(?<![A-Za-z0-9])(?:\$|€|£)\s*99(?:\.00)?(?!\d)(?!,)(?!\.\d)(?!\s*(?:mm|bn|mn|[kmb])\b)(?!\s*(?:million|billion|thousand)\b)",
    r"(?i)(?<![A-Za-z0-9])(?:\$|€|£)\s*299(?:\.00)?(?!\d)(?!,)(?!\.\d)(?!\s*(?:mm|bn|mn|[kmb])\b)(?!\s*(?:million|billion|thousand)\b)",
    r"(?i)(?<![A-Za-z0-9])(?:usd|eur)\s*99(?:\.00)?(?!\d)(?!,)(?!\.\d)(?!\s*(?:mm|bn|mn|[kmb])\b)(?!\s*(?:million|billion|thousand)\b)",
    r"(?i)(?<![A-Za-z0-9])(?:usd|eur)\s*299(?:\.00)?(?!\d)(?!,)(?!\.\d)(?!\s*(?:mm|bn|mn|[kmb])\b)(?!\s*(?:million|billion|thousand)\b)",
    r"(?i)\bper\s+video\b",
    r"(?i)\bpricing\b",
    # The writer speaks figures as words. These are the same stickers, not "ninety-nine million dollars".
    r"(?i)\b(?:two hundred (?:and )?ninety[- ]nine|299)\s+dollars?\b(?!\s+(?:million|billion|thousand)\b)",
    r"(?i)\b(?:ninety[- ]nine|99)\s+dollars?\b(?!\s+(?:million|billion|thousand)\b)",
    r"(?i)(?<![A-Za-z0-9])(?:\$|€|£)\s*\d[\d,]*(?:\.\d+)?\s*/\s*video\b",
]


def _extra_patterns(posting: dict | None) -> list[str]:
    if not posting:
        return []
    c = posting.get("cta") or {}
    raw = c.get("service_price_patterns")
    if raw is None:
        raw = posting.get("service_price_patterns") or []
    return [str(p) for p in raw if p and str(p).strip()]


def service_price_patterns(posting: dict | None = None) -> list[re.Pattern]:
    return [re.compile(p) for p in [*DEFAULT_SERVICE_PRICE_PATTERNS, *_extra_patterns(posting)]]


def service_price_hit(text: str, posting: dict | None = None) -> str | None:
    """The matched service-price phrase, or None when the text is safe to publish."""
    if not text:
        return None
    for pat in service_price_patterns(posting):
        m = pat.search(text)
        if m:
            return m.group(0)
    return None


def reject_service_price(*texts: str, posting: dict | None = None) -> None:
    for text in texts:
        hit = service_price_hit(text or "", posting)
        if hit:
            raise ServicePriceError(f"refusing to publish a price of our service ({hit!r})")


def _strings(obj, keys: tuple[str, ...]) -> list[str]:
    if not isinstance(obj, dict):
        return []
    return [obj[k] for k in keys if isinstance(obj.get(k), str) and obj[k]]


def public_copy(ep: dict | None) -> list[str]:
    """Strings from an episode that can appear on the video, in the caption, or in the title."""
    if not isinstance(ep, dict):
        return []
    out = _strings(ep, ("headline", "hookText", "take", "question", "title", "kicker", "series"))
    out += _strings(ep.get("deal"), ("amount", "round", "valuation"))
    chart = ep.get("chart") or {}
    out += _strings(chart, ("title", "footnote"))
    for point in chart.get("points") or []:
        out += _strings(point, ("display", "label"))
    for scene in ep.get("scenes") or []:
        out += _strings(scene, ("narration",))
    for deal in ep.get("deals") or []:
        out += _strings(deal, ("amount", "what", "company", "round", "lead"))
    out += _strings(ep.get("youtube"), ("title", "hook"))
    return out


def reject_episode(ep: dict | None, posting: dict | None = None, *extra: str) -> None:
    reject_service_price(*public_copy(ep), *extra, posting=posting)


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


def apply(posting: dict, caption: str, k: int) -> tuple[str, str]:
    """(caption with the CTA lines, ledger value 'variant index' or '').

    Refuses the caption, every configured variant, and the offer when any of them prices our service.
    """
    c = settings(posting)
    reject_service_price(caption, posting=posting)
    if not c["enabled"]:
        return caption, ""
    reject_service_price(*c["variants"], c["offer"], posting=posting)
    i, line = pick(c["variants"], k)
    out = with_lines(caption, [line, offer_line(c)])
    reject_service_price(out, posting=posting)
    return out, (str(i) if i >= 0 else "")
