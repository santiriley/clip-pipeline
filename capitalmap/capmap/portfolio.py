"""Track top funds' public portfolio pages over time.

Each morning: snapshot every fund in funds.yaml into data/portfolios/<fund>.json, diff against yesterday, and turn
newly listed companies into deal leads (a funding story from a tier 1-2 outlet found by news search goes into the
inbox). The stored snapshots also answer "is this company really in X's portfolio?" for the writer.
"""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
import yaml
from bs4 import BeautifulSoup

from .config import HERE, user_agent
from .fetch import _clean, _domain, _id, _slug, is_funding, load_inbox, news_search, _save

NOT_COMPANIES = re.compile(
    r"(twitter|x|linkedin|facebook|instagram|youtube|medium|github|google|apple|tiktok|substack|spotify|crunchbase|"
    r"bloomberg|techcrunch|wikipedia|vimeo|calendly|greenhouse|lever|notion|typeform|hubspot|wordpress|cloudflare|"
    r"onetrust|cookiebot|gstatic|googleapis|w3|schema|apps\.apple|play\.google)\.", re.I)
MAX_LEADS = 15  # news searches per run


def funds(cfg) -> list[dict]:
    return yaml.safe_load((HERE / "funds.yaml").read_text())["funds"]


def _dir(cfg) -> Path:
    d = cfg["work_dir"] / "portfolios"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def scrape(cfg, fund: dict) -> dict[str, dict]:
    """{company key: {name, url}} for one fund's portfolio page."""
    r = requests.get(fund["url"], headers={"User-Agent": "Mozilla/5.0 " + user_agent(cfg)}, timeout=40)
    r.raise_for_status()
    out = {}
    if fund.get("type") == "yc":
        for c in r.json():
            name, site = c.get("name", ""), c.get("website", "") or ""
            if name:
                out[_key(name)] = {"name": name, "url": site, "batch": c.get("batch", "")}
        return out
    soup = BeautifulSoup(r.text, "html.parser")
    home = _domain(fund["url"])
    for a in soup.find_all("a", href=True):
        href = urljoin(fund["url"], a["href"])
        d = _domain(href)
        if not d or d == home or d.endswith("." + home) or NOT_COMPANIES.search(d + "."):
            continue
        text = a.get_text(" ", strip=True)
        name = text if 1 < len(text) <= 40 else d.split(".")[0].replace("-", " ").title()
        out.setdefault(_key(d.split(".")[0]), {"name": name, "url": f"https://{urlparse(href).netloc}"})
    return out


def snapshot(cfg, log=print) -> dict[str, list[dict]]:
    """Refresh every fund's snapshot. Returns {fund name: [newly listed companies]}. A fund's first snapshot is a
    baseline and yields nothing, so the first run doesn't flood the inbox."""
    new = {}
    now = datetime.now(timezone.utc).isoformat()
    for f in funds(cfg):
        p = _dir(cfg) / f"{_key(f['name'])}.json"
        try:
            got = scrape(cfg, f)
        except Exception as e:
            log(f"  portfolio {f['name']}: {str(e)[:80]}")
            continue
        if len(got) < 5:  # a JS-rendered or blocked page; keep the old snapshot rather than "lose" the portfolio
            log(f"  portfolio {f['name']}: only {len(got)} links, page probably needs JavaScript; kept old snapshot")
            continue
        old = json.loads(p.read_text()) if p.exists() else None
        companies = (old or {}).get("companies", {})
        added = [] if old is None else [v | {"key": k} for k, v in got.items() if k not in companies]
        for k, v in got.items():
            companies.setdefault(k, v | {"first_seen": now})
        p.write_text(json.dumps({"fund": f["name"], "url": f["url"], "region": f.get("region", ""),
                                 "updated": now, "companies": companies}, indent=1))
        log(f"  portfolio {f['name']}: {len(got)} listed, {len(added)} new" + (" (baseline)" if old is None else ""))
        if added:
            new[f["name"]] = added
    return new


def leads(cfg, new: dict[str, list[dict]], log=print) -> int:
    """Look for a recent funding story about each newly listed company, from an outlet we already trust (tier 1-2
    feed domains), and put it in the inbox. Unknown outlets are ignored: every video shows its source."""
    outlets = {}
    for f in cfg["sources"]["feeds"]:
        outlets.setdefault(_domain(f["url"]).split("/")[0], f)
    kw = cfg["sources"].get("funding_keywords", [])
    max_tier = cfg.get("writer", {}).get("max_tier", 2)
    cutoff = datetime.now(timezone.utc) - timedelta(days=7)
    items = load_inbox(cfg)
    have = {i["id"] for i in items}
    added, searched = 0, 0
    for fund, companies in new.items():
        for c in companies:
            if searched >= MAX_LEADS:
                break
            searched += 1
            for r in news_search(cfg, f'"{c["name"]}" raises'):
                feed = outlets.get(_domain(r["url"]))
                pub = r.get("published")
                if (not feed or feed.get("tier", 3) > max_tier or not is_funding(r["title"], kw)
                        or (pub and datetime.fromisoformat(pub) < cutoff) or _id(r["url"]) in have):
                    continue
                items.append({"id": _id(r["url"]), "title": r["title"], "url": r["url"], "source": feed["name"],
                              "region": feed.get("region", ""), "paywall": feed.get("paywall", "none"),
                              "tier": feed.get("tier", 3), "published": pub or datetime.now(timezone.utc).isoformat(),
                              "summary": r.get("summary", ""), "status": "new", "lead_from": fund})
                have.add(_id(r["url"]))
                added += 1
                log(f"  lead from {fund} portfolio: {r['title'][:80]}")
                break
    if added:
        _save(cfg, items)
    return added


def in_portfolios(cfg, company: str) -> list[str]:
    """Which tracked funds list this company on their portfolio page (by name or domain stem)."""
    keys = {_key(company), _slug(company)} - {""}
    out = []
    for p in _dir(cfg).glob("*.json"):
        snap = json.loads(p.read_text())
        comps = snap.get("companies", {})
        if any(k in comps for k in keys) or any(_key(v.get("name", "")) in keys for v in comps.values()):
            out.append(snap["fund"])
    return sorted(out)


def check(cfg, log=print) -> None:
    for f in funds(cfg):
        try:
            got = scrape(cfg, f)
            sample = ", ".join(v["name"] for v in list(got.values())[:5])
            log(f"  {f['name']:<28} {len(got):>5} companies  e.g. {sample}")
        except Exception as e:
            log(f"  {f['name']:<28} FAILED {str(e)[:70]}")
