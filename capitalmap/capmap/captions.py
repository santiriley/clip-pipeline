"""Caption extras for the growth push: a rotating comment-bait line (and later the paid-video offer).

Kept out of write.py/roundup.py on purpose: those files trigger the paid preview run on a pull request.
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
    """(caption with the CTA lines, ledger value 'variant index' or '')."""
    c = settings(posting)
    if not c["enabled"]:
        return caption, ""
    i, line = pick(c["variants"], k)
    return with_lines(caption, [line, offer_line(c)]), (str(i) if i >= 0 else "")
