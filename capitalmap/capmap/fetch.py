"""Pull funding stories from the RSS feeds in sources.yaml into data/inbox.jsonl."""
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import feedparser
import requests
from bs4 import BeautifulSoup

from .config import user_agent


def _id(url: str) -> str:
    return hashlib.sha1(url.split("?")[0].encode()).hexdigest()[:12]


def inbox_path(cfg) -> Path:
    return cfg["work_dir"] / "inbox.jsonl"


def load_inbox(cfg) -> list[dict]:
    p = inbox_path(cfg)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


def _save(cfg, items: list[dict]) -> None:
    inbox_path(cfg).write_text("".join(json.dumps(i) + "\n" for i in items))


def _when(entry) -> datetime:
    t = entry.get("published_parsed") or entry.get("updated_parsed")
    return datetime(*t[:6], tzinfo=timezone.utc) if t else datetime.now(timezone.utc)


def _clean(html: str) -> str:
    return re.sub(r"\s+", " ", BeautifulSoup(html or "", "html.parser").get_text(" ")).strip()


def is_funding(title: str, keywords: list[str]) -> bool:
    t = title.lower()
    return any(re.search(k, t) for k in keywords)


def feeds(cfg) -> list[dict]:
    """Every enabled feed. Lower-tier outlets are fetched as extra fact sources for corroboration; only outlets at or
    above writer.max_tier can be picked as a story's on-screen source (see write.pick)."""
    return [f for f in cfg["sources"]["feeds"] if f.get("enabled", True)]


def fetch(cfg, log=print) -> int:
    kw = cfg["sources"].get("funding_keywords", [])
    have = {i["id"]: i for i in load_inbox(cfg)}
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    added = 0
    for f in feeds(cfg):
        try:
            r = requests.get(f["url"], headers={"User-Agent": user_agent(cfg)}, timeout=30)
            r.raise_for_status()
            parsed = feedparser.parse(r.content)
        except Exception as e:  # one dead feed shouldn't stop the run
            log(f"  {f['name']}: {e}")
            continue
        n = 0
        for e in parsed.entries:
            title, link = _clean(e.get("title", "")), e.get("link", "")
            if not link or not is_funding(title, kw):
                continue
            i = _id(link)
            if i in have:
                continue
            have[i] = {
                "id": i,
                "title": title,
                "url": link,
                "source": f["name"],
                "region": f.get("region", ""),
                "paywall": f.get("paywall", "none"),
                "tier": f.get("tier", 3),
                "published": _when(e).isoformat(),
                "summary": _clean(e.get("summary", ""))[:1500],
                "status": "new",
            }
            n += 1
        log(f"  {f['name']}: {n} new funding stories")
        added += n
    items = [i for i in have.values() if datetime.fromisoformat(i["published"]) > cutoff]
    items.sort(key=lambda i: i["published"], reverse=True)
    _save(cfg, items)
    return added


def add_url(cfg, url: str, title: str = "") -> dict:
    items = load_inbox(cfg)
    item = {
        "id": _id(url), "title": title or url, "url": url, "source": "manual", "region": "", "tier": 1,
        "paywall": "none", "published": datetime.now(timezone.utc).isoformat(), "summary": "", "status": "new",
    }
    items = [i for i in items if i["id"] != item["id"]] + [item]
    _save(cfg, items)
    return item


def mark(cfg, ids: set[str], status: str) -> None:
    items = load_inbox(cfg)
    for i in items:
        if i["id"] in ids:
            i["status"] = status
    _save(cfg, items)


def article_text(cfg, url: str, limit: int = 18000) -> str:
    """Best-effort article body. Paywalled pages come back short; the writer is told to rely on the summary then."""
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0 " + user_agent(cfg)}, timeout=30)
        r.raise_for_status()
    except Exception as e:
        return f"[could not fetch article: {e}]"
    soup = BeautifulSoup(r.text, "html.parser")
    for t in soup(["script", "style", "nav", "header", "footer", "aside", "form"]):
        t.decompose()
    root = soup.find("article") or soup.find("main") or soup.body or soup
    paras = [p.get_text(" ", strip=True) for p in root.find_all(["p", "li", "h2", "h3"])]
    text = "\n".join(p for p in paras if len(p) > 30)
    return text[:limit]


def check_feeds(cfg, log=print) -> None:
    kw = cfg["sources"].get("funding_keywords", [])
    for f in cfg["sources"]["feeds"]:
        try:
            r = requests.get(f["url"], headers={"User-Agent": user_agent(cfg)}, timeout=30)
            parsed = feedparser.parse(r.content)
            n = len(parsed.entries)
            fund = sum(is_funding(_clean(e.get("title", "")), kw) for e in parsed.entries)
            state = "ok" if r.ok and n else f"HTTP {r.status_code}, {n} entries"
            log(f"  {'on ' if f in feeds(cfg) else 'off'} tier {f.get('tier', 3)} {f['name']:<38} {state:<18} {fund}/{n} look like funding stories")
        except Exception as e:
            log(f"  {'on ' if f in feeds(cfg) else 'off'} tier {f.get('tier', 3)} {f['name']:<38} FAILED: {e}")


# Outlets that usually return a teaser to a script: never used as a corroborating source.
LOCKED = re.compile(r"sifted\.eu|ft\.com|wsj\.com|bloomberg\.com|theinformation\.com|fortune\.com|businessinsider\.com|"
                    r"axios\.com/pro|economist\.com|nytimes\.com|reuters\.com|forbes\.com")
MIN_BODY = 1200


def _domain(url: str) -> str:
    return re.sub(r"^www\.", "", urlparse(url).netloc.lower())


def web_search(cfg, query: str, n: int = 10) -> list[dict]:
    """Bing web results as RSS: [{title, url}]. Finds company newsrooms and investor blogs, which news search misses."""
    try:
        r = requests.get("https://www.bing.com/search", params={"q": query, "format": "rss", "setlang": "en-us", "cc": "US"},
                         headers={"User-Agent": "Mozilla/5.0 " + user_agent(cfg)}, timeout=20)
        r.raise_for_status()
    except Exception:
        return []
    return [{"title": _clean(e.get("title", "")), "url": e.get("link", "")} for e in feedparser.parse(r.content).entries[:n]]


def _slug(name: str) -> str:
    """'Aikido Security' -> 'aikido'; 'Index Ventures' -> 'indexventures'. Used to spot first-party domains."""
    words = [w for w in re.findall(r"[a-z0-9]+", name.lower()) if w not in {"the", "inc", "ai", "labs", "security", "technologies"}]
    return words[0] if words else ""


def first_party(cfg, company: str, investor: str = "") -> list[dict]:
    """The company's own newsroom/blog post and the lead investor's announcement, when search can find them.
    Only results on a domain that carries the company's or investor's name count as first-party."""
    out = []
    for who, q in ((company, f'"{company}" announces funding round blog'),
                   (investor, f'"{investor}" "{company}" investment') if investor else (None, None)):
        if not who:
            continue
        slugs = {_slug(who), re.sub(r"[^a-z0-9]", "", who.lower())} - {""}
        for c in web_search(cfg, q):
            d = _domain(c["url"]).replace("-", "")
            if any(s in d for s in slugs):
                out.append(c)
    return out


def news_search(cfg, query: str, n: int = 12) -> list[dict]:
    """Bing News RSS for a query: [{title, url}]. Free, no key; links are unwrapped from Bing's click redirect."""
    try:
        r = requests.get("https://www.bing.com/news/search", params={"q": query, "format": "rss", "setlang": "en-us", "cc": "US"},
                         headers={"User-Agent": "Mozilla/5.0 " + user_agent(cfg)}, timeout=20)
        r.raise_for_status()
    except Exception:
        return []
    out = []
    for e in feedparser.parse(r.content).entries[:n]:
        link = e.get("link", "")
        q = parse_qs(urlparse(link).query)
        link = unquote(q["url"][0]) if "url" in q else link
        out.append({"title": _clean(e.get("title", "")), "url": link})
    return out


_EN = re.compile(r"\b(the|and|of|to|with|for|is|its|has)\b", re.I)


def _english(text: str) -> bool:
    """Cheap language check: English prose has these function words at roughly 1 in 8 words."""
    words = len(text.split()) or 1
    return len(_EN.findall(text)) / words > 0.08


def corroborate(cfg, item: dict, company: str, want: int = 3, investor: str = "", log=print) -> list[dict]:
    """Up to `want` other open, full-text articles about the same deal: other feeds in the inbox first (press wires,
    deal wires, trade press), then a news search. Each is [{source, url, text}] with at least MIN_BODY characters
    that actually name the company."""
    name = company.strip()
    if not name:
        return []
    seen = {_domain(item["url"])}
    # First-party first: the company's own announcement and the lead investor's post are the best fact checks.
    cands = first_party(cfg, name, investor.strip())
    cands += [{"title": i["title"], "url": i["url"]} for i in load_inbox(cfg)
             if i["id"] != item["id"] and name.lower() in i["title"].lower()]
    # Bing News RSS returns nothing for queries with OR, so run plain searches.
    cands += news_search(cfg, f'"{name}" raises')
    cands += news_search(cfg, f'"{name}" funding')
    found = []
    for c in cands:
        d = _domain(c["url"])
        if not d or d in seen or LOCKED.search(c["url"]) or d.endswith("msn.com"):
            continue
        seen.add(d)
        text = article_text(cfg, c["url"])
        if len(text) >= MIN_BODY and name.lower() in text.lower() and _english(text):
            found.append({"source": d, "url": c["url"], "text": text[:9000]})
            if len(found) >= want:
                break
    log(f"    corroboration for {name}: {len(found)} open source(s) " + ", ".join(f["source"] for f in found))
    return found
