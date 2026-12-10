"""Opt-in origin/pivot episodes: how a famous company started, with the globe walking the founder's route.

Off unless writer.formats.origin.enabled is true, so the morning draft does not change.
The investor-map format is not implemented here. Its tag id `investor-map` is reserved for branch
investor-map-series. This module does not draft it and does not read a config block for it.
"""
from .story import origin_candidate

ORIGIN_SERIES = "HOW IT STARTED"

ORIGIN_RULES = """
This episode is an origin and pivot story: how this company started, told inside the venture niche.
Same voice, accuracy rules, and hook formula as a deal video. Use the story-shape length when that variant is active.
- The opening line is a paradox or "X didn't [the obvious start], they [what the source says they actually did]".
- Then the cause, in the order the source tells it. The map traces the founder's route.
- route: the stops in order, excluding the company's current city (that pin already exists). Every stop's city
  must be named in the source text. If the source does not name at least one earlier city, leave route empty
  and set usable to false. Never invent a garage, a dropout, a year, or a city.
- End on a payoff line that answers the opening. Put that line in `question`. Not a yes/no. Not an investment verdict.
- Investors are the people or firms the source says backed the start, with cities only when the source gives them.
Set usable to false when the text is not actually about how this company started or pivoted.
"""


def origin_enabled(cfg: dict | None) -> bool:
    block = ((cfg or {}).get("writer") or {}).get("formats") or {}
    return bool((block.get("origin") or {}).get("enabled"))


def draft_origin(cfg, log=print):
    """One origin draft from today's inbox, or None. Returns immediately when the format is off (no model call)."""
    if not origin_enabled(cfg):
        return None
    from .fetch import load_inbox, mark
    from .story import script_variant, surprise_bonus, test_format_for, ab_index
    from .write import write_one

    pool = [i for i in load_inbox(cfg) if i.get("status") == "new" and origin_candidate(i)]
    if not pool:
        log("  origin: no sourced founding story in the inbox")
        return None
    pool.sort(key=lambda i: -surprise_bonus(f"{i.get('title', '')} {i.get('summary', '')}"))
    item = pool[0]
    variant = script_variant(cfg, ab_index(cfg))
    log(f"  origin writing: {item['title'][:80]}")
    ep = write_one(cfg, item, log, variant=variant, rules=ORIGIN_RULES, episode_format="origin")
    if not ep:
        mark(cfg, {item["id"]}, "skipped")
        return None
    ep["format"] = "origin"
    ep["testFormat"] = test_format_for(
        f"{item.get('title', '')} {item.get('summary', '')}", "origin")
    ep["scriptVariant"] = variant
    from .write import load_draft, save_draft
    review = load_draft(cfg, ep["id"])["review"]
    save_draft(cfg, ep, review)
    mark(cfg, {item["id"]}, "drafted")
    log(f"  origin drafted: {ep['company']['name']}")
    return ep
