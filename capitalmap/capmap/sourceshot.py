"""Screenshot the source article's headline area for on-screen proof, plus its title/date as a fallback card."""
import os
import re
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from .config import user_agent

# Pop-ups that cover headlines: cookie banners, paywall modals, newsletter prompts, sticky nav.
CLEAN_JS = r"""
() => {
  const kill = (el) => { try { el.remove(); } catch (e) {} };
  document.querySelectorAll('[id*="cookie" i],[class*="cookie" i],[id*="consent" i],[class*="consent" i],[class*="paywall" i],[id*="paywall" i],[class*="modal" i],[class*="newsletter" i],[aria-modal="true"],iframe').forEach(kill);
  for (const el of document.querySelectorAll('body *')) {
    const cs = getComputedStyle(el);
    if ((cs.position === 'fixed' || cs.position === 'sticky') && el.tagName !== 'H1') kill(el);
  }
  document.documentElement.style.overflow = 'auto';
  document.body.style.overflow = 'auto';
}
"""


def metadata(cfg, url: str) -> dict:
    """Title, outlet and publish date from the page's own meta tags."""
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0 " + user_agent(cfg)}, timeout=30)
        soup = BeautifulSoup(r.text, "html.parser")
    except Exception:
        return {}

    def meta(*names):
        for n in names:
            t = soup.find("meta", attrs={"property": n}) or soup.find("meta", attrs={"name": n})
            if t and t.get("content"):
                return t["content"].strip()
        return ""

    title = meta("og:title", "twitter:title") or (soup.title.string.strip() if soup.title and soup.title.string else "")
    date = meta("article:published_time", "og:published_time", "date", "parsely-pub-date")
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", date or "")
    if m:
        import calendar
        date = f"{calendar.month_abbr[int(m[2])]} {int(m[3])}, {m[1]}"
    return {"title": title, "published": date, "site": meta("og:site_name")}


def _launch(p):
    """Your installed Google Chrome if there is one (no extra download), else Playwright's own Chromium."""
    exe = os.getenv("CAPMAP_CHROME")
    if exe:
        return p.chromium.launch(executable_path=exe)
    try:
        return p.chromium.launch(channel="chrome")
    except Exception:
        return p.chromium.launch()


def screenshot(url: str, out: Path) -> bool:
    """Headline + byline area of the article, 2x for sharp text. Needs `pip install playwright && playwright install chromium`."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False
    try:
        with sync_playwright() as p:
            b = _launch(p)
            pg = b.new_page(viewport={"width": 900, "height": 1400}, device_scale_factor=2,
                            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36")
            pg.goto(url, wait_until="domcontentloaded", timeout=45000)
            pg.wait_for_timeout(2500)
            pg.evaluate(CLEAN_JS)
            h1 = pg.query_selector("article h1") or pg.query_selector("main h1") or pg.query_selector("h1")
            if not h1:
                b.close()
                return False
            h1.scroll_into_view_if_needed()
            pg.wait_for_timeout(300)
            box = h1.bounding_box()
            if not box or box["height"] < 20:
                b.close()
                return False
            top = max(0, box["y"] - 90)
            pg.screenshot(path=str(out), clip={"x": 0, "y": top, "width": 900, "height": min(480, box["height"] + 230)})
            b.close()
            return out.exists()
    except Exception:
        return False


def attach(cfg, ep: dict, log=print) -> dict:
    public = Path(cfg["render"]["video_dir"]) / "public" / "episodes" / ep["id"]
    public.mkdir(parents=True, exist_ok=True)
    meta = metadata(cfg, ep["source"]["url"])
    if meta.get("title"):
        ep["source"].setdefault("title", meta["title"])
    if meta.get("published"):
        ep["source"].setdefault("published", meta["published"])
    shot = public / "source.png"
    if screenshot(ep["source"]["url"], shot):
        ep["source"]["shot"] = f"episodes/{ep['id']}/source.png"
        log(f"  source screenshot: {shot}")
    else:
        ep["source"].pop("shot", None)
        log("  no screenshot (playwright missing or page blocked); using the title card")
    return ep
