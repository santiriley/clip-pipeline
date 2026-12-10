"""Pull funding stories from the RSS feeds in sources.yaml into data/inbox.jsonl."""
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, unquote, urljoin, urlparse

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


def keywords_for(feed: dict, cfg: dict) -> list[str]:
    """A feed may carry its own keyword list. An empty list falls back to the global one."""
    own = feed.get("keywords")
    if own:
        return list(own)
    return list((cfg.get("sources") or {}).get("funding_keywords") or [])


def feeds(cfg) -> list[dict]:
    """Every enabled feed. Lower-tier outlets are fetched as extra fact sources for corroboration; only outlets at or
    above writer.max_tier can be picked as a story's on-screen source (see write.pick)."""
    return [f for f in cfg["sources"]["feeds"] if f.get("enabled", True)]


def fetch(cfg, log=print) -> int:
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
            if not link or not is_funding(title, keywords_for(f, cfg)):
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
    items = [i for i in have.values() if datetime.fromisoformat(i.get("found") or i["published"]) > cutoff]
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
    for f in cfg["sources"]["feeds"]:
        try:
            r = requests.get(f["url"], headers={"User-Agent": user_agent(cfg)}, timeout=30)
            parsed = feedparser.parse(r.content)
            kw = keywords_for(f, cfg)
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


# Where the bigger leads post their own deal announcements. Listing pages are scanned for a link naming the company.
VC_NEWS = {
    "andreessen": ["https://a16z.com/news-content/"], "a16z": ["https://a16z.com/news-content/"],
    "sequoia": ["https://sequoiacap.com/stories/"], "accel": ["https://www.accel.com/noteworthies"],
    "index ventures": ["https://www.indexventures.com/perspectives/"], "lightspeed": ["https://lsvp.com/stories/"],
    "general catalyst": ["https://www.generalcatalyst.com/stories"], "kleiner": ["https://www.kleinerperkins.com/perspectives/"],
    "greylock": ["https://greylock.com/greymatter/"], "balderton": ["https://www.balderton.com/news/"],
    "atomico": ["https://atomico.com/insights"], "ivp": ["https://www.ivp.com/news/"],
    "insight partners": ["https://www.insightpartners.com/ideas/"], "bessemer": ["https://www.bvp.com/news"],
    "khosla": ["https://www.khoslaventures.com/posts"], "northzone": ["https://northzone.com/news/"],
    "creandum": ["https://creandum.com/news/"], "psg": ["https://www.psgequity.com/news/"],
    "lakestar": ["https://www.lakestar.com/news"], "eqt ventures": ["https://eqtgroup.com/news"],
}
COMPANY_PAGES = ["/blog", "/news", "/newsroom", "/press", "/press-releases", "/company/news"]
DEAL_WORDS = re.compile(r"rais|series|funding|seed|round|invest|backed|capital", re.I)


def _html(cfg, url: str):
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0 " + user_agent(cfg)}, timeout=20)
        r.raise_for_status()
        return BeautifulSoup(r.text, "html.parser")
    except Exception:
        return None


def _slug(name: str) -> str:
    """'Aikido Security' -> 'aikido'. Used to spot the company's own domain."""
    words = [w for w in re.findall(r"[a-z0-9]+", name.lower()) if w not in {"the", "inc", "ai", "labs", "security", "technologies"}]
    return words[0] if words else ""


def company_site(cfg, company: str, article_urls: list[str]) -> str:
    """The company's homepage, taken from outbound links in articles about the deal (outlets link the company)."""
    slug = _slug(company)
    if not slug:
        return ""
    for url in article_urls[:4]:
        soup = _html(cfg, url)
        if not soup:
            continue
        here = _domain(url)
        for a in soup.find_all("a", href=True):
            d = _domain(a["href"])
            if d and d != here and slug in d.split(".")[0].replace("-", "") and not LOCKED.search(d):
                return f"https://{urlparse(a['href']).netloc}"
    return ""


def _links_naming(soup, base: str, must) -> list[str]:
    out = []
    for a in soup.find_all("a", href=True):
        href = urljoin(base, a["href"])
        if must.search(a.get_text(" ", strip=True) + " " + href) and href not in out:
            out.append(href)
    return out


def first_party(cfg, company: str, investor: str = "", article_urls: list[str] | None = None, log=print) -> list[dict]:
    """The company's own announcement (found via its blog/news pages) and the lead investor's post (from a short list
    of VC news pages). Direct fetches, no search engine: free search doesn't index these pages (tested Dec 7)."""
    out = []
    site = company_site(cfg, company, article_urls or [])
    if site:
        for path in COMPANY_PAGES:
            soup = _html(cfg, site + path)
            if not soup:
                continue
            same = [u for u in _links_naming(soup, site + path, DEAL_WORDS) if _domain(u) == _domain(site)
                    and urlparse(u).path.rstrip("/") not in {p.rstrip("/") for p in COMPANY_PAGES} | {""}]
            if same:
                out.append({"title": "company announcement", "url": same[0]})
                break
    slug = _slug(company)
    inv = investor.lower()
    if slug and inv:
        pat = re.compile(re.escape(slug), re.I)
        for key, pages in VC_NEWS.items():
            if key in inv:
                for page in pages:
                    soup = _html(cfg, page)
                    hits = _links_naming(soup, page, pat) if soup else []
                    if hits:
                        out.append({"title": "investor announcement", "url": hits[0]})
                        break
                break
    log(f"    first-party for {company}: site={site or 'not found'}, {len(out)} page(s)")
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
        t = e.get("published_parsed")
        out.append({"title": _clean(e.get("title", "")), "url": link, "summary": _clean(e.get("summary", ""))[:1500],
                    "published": datetime(*t[:6], tzinfo=timezone.utc).isoformat() if t else ""})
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
    inbox = [{"title": i["title"], "url": i["url"]} for i in load_inbox(cfg)
             if i["id"] != item["id"] and name.lower() in i["title"].lower()]
    # Bing News RSS returns nothing for queries with OR, so run plain searches.
    news = news_search(cfg, f'"{name}" raises') + news_search(cfg, f'"{name}" funding')
    # First-party first: the company's own announcement and the lead investor's post are the best fact checks.
    open_urls = [item["url"]] + [c["url"] for c in news if not LOCKED.search(c["url"])]
    cands = first_party(cfg, name, investor.strip(), open_urls, log) + inbox + news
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
