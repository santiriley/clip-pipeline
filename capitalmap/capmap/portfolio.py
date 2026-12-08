"""Track top funds' public portfolio pages over time.

Each morning: snapshot every fund in funds.yaml into data/portfolios/<fund>.json, diff against yesterday, and turn
newly listed companies into deal leads (a funding story from a tier 1-2 outlet found by news search goes into the
inbox). The stored snapshots also answer "is this company really in X's portfolio?" for the writer.
"""
import html
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
import yaml
from bs4 import BeautifulSoup

from .config import HERE, user_agent
from .fetch import _domain, _id, is_funding, load_inbox, news_search, _save

NOT_COMPANIES = re.compile(
    r"(twitter|x|linkedin|facebook|instagram|youtube|medium|github|google|apple|tiktok|substack|spotify|crunchbase|"
    r"bloomberg|techcrunch|wikipedia|vimeo|calendly|greenhouse|lever|notion|typeform|hubspot|wordpress|cloudflare|"
    r"onetrust|cookiebot|gstatic|googleapis|w3|schema|apps\.apple|play\.google)\.", re.I)
# Link texts that are site furniture, not company names.
JUNK = re.compile(r"^(website|web|site|app|apps|visit|visit site|learn more|read more|more|view|view all|see all|link|"
                  r"lp login|lp portal|login|log in|sign in|portal|investor login|go login|credits|careers|jobs|press|"
                  r"news|blog|contact|about|team|home|menu|privacy|terms|cookies|co|inc|frontier|forge|not optional|"
                  r"portfolio|companies|subscribe|podcast|download|watch|listen|share|next|previous|back)$", re.I)
MAX_LEADS = 20  # portfolio companies researched per run (2 news searches each)
LEAD_SINCE = datetime(2025, 1, 1, tzinfo=timezone.utc)  # 2025-26 rounds at portfolio companies are fair game as a fallback


def _page(cfg, fund: dict) -> str:
    """Page HTML. render: js pages are opened in headless Chromium (Playwright) and scrolled so lazy lists load."""
    if fund.get("render") != "js":
        r = requests.get(fund["url"], headers={"User-Agent": "Mozilla/5.0 " + user_agent(cfg)}, timeout=40)
        r.raise_for_status()
        return r.text
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(user_agent="Mozilla/5.0 " + user_agent(cfg))
        pg.goto(fund["url"], wait_until="networkidle", timeout=60000)
        for _ in range(int(fund.get("scrolls", 6))):
            pg.mouse.wheel(0, 4000)
            pg.wait_for_timeout(700)
        html = pg.content()
        b.close()
    return html


def funds(cfg) -> list[dict]:
    return yaml.safe_load((HERE / "funds.yaml").read_text())["funds"]


def _dir(cfg) -> Path:
    d = cfg["work_dir"] / "portfolios"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _unescape(name: str) -> str:
    """Undo JSON (\\u00e9, \\/) and HTML (&amp;) escapes in a name cut out of raw page text."""
    name = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), name).replace("\\/", "/")
    return html.unescape(name).strip()


def scrape(cfg, fund: dict) -> dict[str, dict]:
    """{company key: {name, url}} for one fund's portfolio. A url with {page} is fetched page by page (up to
    `pages`, default 50) until a page adds no new company or answers with an error."""
    if "{page}" not in fund["url"]:
        return _scrape_one(cfg, fund)
    out: dict[str, dict] = {}
    for n in range(1, int(fund.get("pages", 50)) + 1):
        try:
            got = _scrape_one(cfg, {**fund, "url": fund["url"].replace("{page}", str(n))})
        except requests.HTTPError:
            if n == 1:
                raise
            break
        new = {k: v for k, v in got.items() if k not in out}
        if not new:
            break
        out = {**out, **new}
    return out


def _scrape_one(cfg, fund: dict) -> dict[str, dict]:
    out = {}
    if fund.get("type") == "regex":  # raw text (sitemap XML, markdown, JSON): a name is the pattern's first group
        for m in re.finditer(fund["pattern"], _page(cfg, fund)):
            name = _unescape(m.group(1))
            if fund.get("slug"):  # a URL slug such as "isomorphic-labs" -> "Isomorphic Labs"
                name = name.strip("/").replace("-", " ").replace("_", " ").title()
            if 1 < len(name) <= 40 and not JUNK.match(name):
                out.setdefault(_key(name), {"name": name, "url": ""})
        return out
    if fund.get("type") == "yc":
        r = requests.get(fund["url"], headers={"User-Agent": "Mozilla/5.0 " + user_agent(cfg)}, timeout=60)
        r.raise_for_status()
        for c in r.json():
            name, site = c.get("name", ""), c.get("website", "") or ""
            if name:
                out[_key(name)] = {"name": name, "url": site, "batch": c.get("batch", "")}
        return out
    soup = BeautifulSoup(_page(cfg, fund), "html.parser")
    home = _domain(fund["url"])
    if fund.get("selector"):  # per-fund CSS selector for company-name elements
        for el in soup.select(fund["selector"]):
            # attr: read the name from an attribute (a logo's alt text) instead of the element's text
            name = (el.get(fund["attr"]) or "").strip() if fund.get("attr") else el.get_text(" ", strip=True)
            if not (1 < len(name) <= 40) or JUNK.match(name):
                continue
            a = el if el.name == "a" else (el.find_parent("a") or el.find("a"))
            href = urljoin(fund["url"], a["href"]) if a and a.get("href") else ""
            url = f"https://{urlparse(href).netloc}" if href and _domain(href) != home else ""
            out.setdefault(_key(name), {"name": name, "url": url})
        return out
    for a in soup.find_all("a", href=True):
        href = urljoin(fund["url"], a["href"])
        d = _domain(href)
        if not d or d == home or d.endswith("." + home) or NOT_COMPANIES.search(d + "."):
            continue
        text = a.get_text(" ", strip=True)
        stem = d.split(".")[0].replace("-", " ").title()
        name = text if 1 < len(text) <= 40 and not JUNK.match(text) else stem
        if JUNK.match(name) or len(name) < 2:
            continue
        out.setdefault(_key(name), {"name": name, "url": f"https://{urlparse(href).netloc}"})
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


def _research_order(cfg, new: dict[str, list[dict]]) -> list[tuple[str, dict]]:
    """Companies to research today: newly listed ones first, then a rotation through every tracked portfolio,
    least recently researched first, alternating funds so YC's thousands don't crowd out the others."""
    seen_path = _dir(cfg) / "_researched.json"
    seen = json.loads(seen_path.read_text()) if seen_path.exists() else {}
    order = [(fund, c) for fund, cs in new.items() for c in cs]
    per_fund = []
    for p in sorted(_dir(cfg).glob("*.json")):
        if p.name.startswith("_"):
            continue
        snap = json.loads(p.read_text())
        cs = sorted(snap.get("companies", {}).items(), key=lambda kv: seen.get(kv[0], ""))
        per_fund.append([(snap["fund"], v | {"key": k}) for k, v in cs])
    i = 0
    while any(per_fund) and len(order) < 400:
        lst = per_fund[i % len(per_fund)]
        if lst:
            order.append(lst.pop(0))
        i += 1
    return order


def leads(cfg, new: dict[str, list[dict]], log=print) -> int:
    """Research portfolio companies as a pool of story ideas (used only when fresh news can't fill the day). Each day up to MAX_LEADS companies (new listings first,
    then a rotation) get a news search; a funding story since LEAD_SINCE by an outlet we already trust
    (tier 1-2 feed domains) goes into the inbox. Unknown outlets are ignored: every video shows its source."""
    outlets = {}
    for f in cfg["sources"]["feeds"]:
        outlets.setdefault(_domain(f["url"]), f)
    kw = cfg["sources"].get("funding_keywords", [])
    max_tier = cfg.get("writer", {}).get("max_tier", 2)
    now = datetime.now(timezone.utc)
    cutoff = LEAD_SINCE
    items = load_inbox(cfg)
    have = {i["id"] for i in items}
    seen_path = _dir(cfg) / "_researched.json"
    seen = json.loads(seen_path.read_text()) if seen_path.exists() else {}
    added, searched, done = 0, 0, set()
    for fund, c in _research_order(cfg, new):
        if searched >= MAX_LEADS:
            break
        if c["key"] in done:
            continue
        done.add(c["key"])
        searched += 1
        seen[c["key"]] = now.isoformat()
        for r in news_search(cfg, f'"{c["name"]}" raises') + news_search(cfg, f'"{c["name"]}" funding'):
            feed = outlets.get(_domain(r["url"]))
            pub = r.get("published")
            if (not feed or feed.get("tier", 3) > max_tier or not is_funding(r["title"], kw)
                    or c["name"].lower() not in r["title"].lower()
                    or (pub and datetime.fromisoformat(pub) < cutoff) or _id(r["url"]) in have):
                continue
            items.append({"id": _id(r["url"]), "title": r["title"], "url": r["url"], "source": feed["name"],
                          "region": feed.get("region", ""), "paywall": feed.get("paywall", "none"),
                          "tier": feed.get("tier", 3), "published": pub or now.isoformat(), "found": now.isoformat(),
                          "summary": r.get("summary", ""), "status": "new", "lead_from": fund})
            have.add(_id(r["url"]))
            added += 1
            log(f"  lead from {fund} portfolio: {r['title'][:80]}")
            break
    seen_path.write_text(json.dumps(seen))
    if added:
        _save(cfg, items)
    log(f"  portfolio research: {searched} companies searched, {added} leads")
    return added


def in_portfolios(cfg, company: str, site: str = "") -> list[str]:
    """Which tracked funds list this company on their portfolio page. Whole-name match only; when both the company's
    site and the fund's link are known they must be the same domain (two companies can share a name)."""
    key = _key(company)
    want = _domain(site) if site else ""
    out = []
    for p in _dir(cfg).glob("*.json"):
        if p.name.startswith("_"):
            continue
        snap = json.loads(p.read_text())
        for k, v in snap.get("companies", {}).items():
            if key not in (k, _key(v.get("name", ""))):
                continue
            have = _domain(v.get("url", "")) if v.get("url") else ""
            if want and have and want != have:
                continue
            out.append(snap["fund"])
            break
    return sorted(out)


def check(cfg, log=print) -> None:
    for f in funds(cfg):
        try:
            got = scrape(cfg, f)
            sample = ", ".join(v["name"] for v in list(got.values())[:5])
            log(f"  {f['name']:<28} {len(got):>5} companies  e.g. {sample}")
        except Exception as e:
            log(f"  {f['name']:<28} FAILED {str(e)[:70]}")
