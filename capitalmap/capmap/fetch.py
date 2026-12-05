"""Pull funding stories from the RSS feeds in sources.yaml into data/inbox.jsonl."""
import hashlib
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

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
    """Enabled feeds at or above the quality bar (writer.max_tier). Lower tiers never reach a draft."""
    max_tier = cfg.get("writer", {}).get("max_tier", 2)
    return [f for f in cfg["sources"]["feeds"] if f.get("enabled", True) and f.get("tier", 3) <= max_tier]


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
