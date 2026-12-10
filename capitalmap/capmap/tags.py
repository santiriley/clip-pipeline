"""@handles of the featured startup and its lead investors, per platform, for the caption. Never invented.

A handle is used only when it comes from:
  1. capitalmap/handles.yaml, the checked lookup table (investors, famous names);
  2. the company's own website: the social links on its homepage (company.site), one per platform, else nothing;
  3. ep.company.handles, which the writer fills only with handles that appear verbatim in the source article.
Anything else stays untagged.
"""
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent.parent  # capitalmap/

# Postiz provider / settings __type -> handles.yaml key
PLATFORM_KEY = {"x": "x", "twitter": "x", "instagram": "instagram", "instagram-standalone": "instagram",
                "tiktok": "tiktok", "tiktok-business": "tiktok", "youtube": "youtube", "facebook": "facebook"}

_RESERVED = {
    "x": {"intent", "share", "home", "hashtag", "i", "search", "login", "signup", "explore", "settings", "privacy",
          "tos", "messages", "notifications", "compose"},
    "instagram": {"p", "reel", "reels", "explore", "accounts", "stories", "tv", "direct"},
    "facebook": {"sharer", "sharer.php", "share", "dialog", "plugins", "tr", "profile.php", "groups", "events",
                 "watch", "login", "pages", "policies", "help"},
}
_LINK = {
    "x": re.compile(r"^https?://(?:www\.|mobile\.)?(?:twitter|x)\.com/([A-Za-z0-9_]{1,15})/?(?:[?#].*)?$", re.I),
    "instagram": re.compile(r"^https?://(?:www\.)?instagram\.com/([A-Za-z0-9_.]{1,30})/?(?:[?#].*)?$", re.I),
    "tiktok": re.compile(r"^https?://(?:www\.)?tiktok\.com/@([A-Za-z0-9_.]{2,24})/?(?:[?#].*)?$", re.I),
    "youtube": re.compile(r"^https?://(?:www\.)?youtube\.com/@([A-Za-z0-9_.-]{3,30})/?(?:[?#].*)?$", re.I),
    "facebook": re.compile(r"^https?://(?:www\.|m\.)?facebook\.com/([A-Za-z0-9.]{5,50})/?(?:[?#].*)?$", re.I),
}
HANDLE = re.compile(r"^@[A-Za-z0-9_.-]{1,30}$")


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (name or "").lower()).strip()


def load_table(path: Path | None = None) -> dict[str, dict]:
    """{normalized name or alias: entry}."""
    p = path or HERE / "handles.yaml"
    if not p.exists():
        return {}
    out = {}
    for e in (yaml.safe_load(p.read_text()) or {}).get("entities", []):
        for n in [e.get("name", "")] + list(e.get("aliases") or []):
            if norm(n):
                out[norm(n)] = e
    return out


def lookup(table: dict, name: str, platform: str) -> str:
    """Handle for a name on a platform from the table, trying 'Andreessen Horowitz (a16z)' as a whole, then each part."""
    key = PLATFORM_KEY.get(platform, platform)
    tries = [name] + re.findall(r"\(([^)]+)\)", name or "") + [re.sub(r"\s*\([^)]*\)", "", name or "")]
    for t in tries:
        e = table.get(norm(t))
        if e and e.get(key) and HANDLE.match(str(e[key])):
            return str(e[key])
    return ""


def links_to_handles(hrefs: list[str]) -> dict[str, str]:
    """Social links found on a company's homepage -> {platform: @handle}, only where exactly one account shows up."""
    found: dict[str, set[str]] = {}
    for h in hrefs:
        for key, rx in _LINK.items():
            m = rx.match((h or "").strip())
            if m and m.group(1).lower() not in _RESERVED.get(key, set()):
                found.setdefault(key, set()).add(m.group(1).lower() if key != "x" else m.group(1))
    out = {}
    for key, names in found.items():
        if len({n.lower() for n in names}) == 1:
            out[key] = "@" + sorted(names)[0]
    return out


def site_handles(cfg, domain: str, log=print, get=None) -> dict[str, str]:
    """The company's own social links, cached in data/handles-site.json (one fetch per domain)."""
    domain = re.sub(r"^https?://", "", (domain or "").strip()).strip("/").lower()
    if not domain or "/" in domain or "." not in domain:
        return {}
    cache_p = cfg["work_dir"] / "handles-site.json"
    cache = json.loads(cache_p.read_text()) if cache_p.exists() else {}
    if domain in cache:
        return cache[domain].get("handles", {})
    handles = {}
    try:
        if get is None:
            import requests
            from .config import user_agent
            get = lambda url: requests.get(url, timeout=12, headers={"User-Agent": user_agent(cfg)}).text  # noqa: E731
        from bs4 import BeautifulSoup
        html = get(f"https://{domain}")
        handles = links_to_handles([a.get("href", "") for a in BeautifulSoup(html, "html.parser").find_all("a")])
    except Exception as e:
        log(f"  tags: could not read {domain}: {str(e)[:120]}")
    cache[domain] = {"handles": handles, "source": f"https://{domain}", "checked": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    cache_p.write_text(json.dumps(cache, indent=1, sort_keys=True))
    return handles


def entities(ep: dict) -> tuple[dict | None, list[str]]:
    """(company, lead investor names) for an episode; the 24h reel has no single company, only its deals' leads."""
    if ep.get("format") == "roundup":
        leads = []
        for d in ep.get("deals", []):
            leads += [x.strip() for x in re.split(r",| and | \+ ", d.get("lead") or "") if x.strip()]
        return None, leads
    return ep.get("company"), [i["name"] for i in ep.get("investors", []) if i.get("lead")]


def handles_for(cfg, ep: dict, platform: str, table: dict | None = None, log=print, get=None) -> tuple[str, list[str]]:
    """(company handle or '', lead investor handles) for one platform."""
    key = PLATFORM_KEY.get(platform, platform)
    table = load_table() if table is None else table
    company, leads = entities(ep)
    ch = ""
    if company:
        ch = lookup(table, company.get("name", ""), key) or str((company.get("handles") or {}).get(key, ""))
        if not ch and company.get("site") and (cfg["posting"].get("tags") or {}).get("from_company_site", True):
            ch = site_handles(cfg, company["site"], log, get).get(key, "")
        ch = ch if HANDLE.match(ch or "") else ""
    inv = []
    for n in leads:
        h = lookup(table, n, key)
        if h and h.lower() not in {x.lower() for x in inv} and h.lower() != ch.lower():
            inv.append(h)
    return ch, inv


def tag_line(company: str, investors: list[str], most: int = 4) -> str:
    """'@pangram · led by @a16z' / 'Led by @a16z @sequoia' / ''."""
    investors = investors[: max(0, most - (1 if company else 0))]
    if company and investors:
        return f"{company} · led by {' '.join(investors)}"
    if company:
        return company
    if investors:
        return f"Led by {' '.join(investors)}"
    return ""


def with_tags(caption: str, line: str, platform: str) -> str:
    """X: right after the first paragraph (its 280-character cut keeps the head). Others: before the hashtags."""
    if not line:
        return caption
    if PLATFORM_KEY.get(platform, platform) == "x":
        head, sep, rest = caption.partition("\n\n")
        return f"{head}\n\n{line}" + (f"\n\n{rest}" if sep else "")
    from .captions import with_lines
    return with_lines(caption, [line])


def captions_by_platform(cfg, ep: dict, caption: str, log=print, get=None) -> dict[str, str]:
    """{config platform name: caption with that platform's tags}, only for platforms that get tags."""
    posting = cfg["posting"]
    t = posting.get("tags") or {}
    if not t.get("enabled"):
        return {}
    allowed = set(t.get("platforms") or ["x", "instagram", "tiktok", "youtube"])
    table = load_table()
    out = {}
    for name, p in posting.get("platforms", {}).items():
        typ = p.get("settings", {}).get("__type", name)
        key = PLATFORM_KEY.get(typ, PLATFORM_KEY.get(name, name))
        if key not in allowed or not p.get("integration_id"):
            continue
        ch, inv = handles_for(cfg, ep, key, table, log, get)
        line = tag_line(ch, inv, t.get("max", 4))
        if line:
            out[name] = with_tags(caption, line, key)
            log(f"  tags {name}: {line}")
    return out
