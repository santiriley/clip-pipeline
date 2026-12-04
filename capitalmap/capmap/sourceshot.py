"""Screenshot the source article's headline area for on-screen proof, plus its title/date as a fallback card."""
import os
import re
from pathlib import Path

import requests
from bs4 import BeautifulSoup

from .config import user_agent

# Pop-ups that cover headlines: cookie banners, paywall modals, newsletter prompts. A fixed or sticky bar at the very
# top is usually the outlet's logo header, so it's pinned in place rather than removed.
CLEAN_JS = r"""
() => {
  const kill = (el) => { try { el.remove(); } catch (e) {} };
  document.querySelectorAll('[id*="cookie" i],[class*="cookie" i],[id*="consent" i],[class*="consent" i],[class*="paywall" i],[id*="paywall" i],[class*="modal" i],[class*="newsletter" i],[class*="popup" i],[aria-modal="true"],iframe').forEach(kill);
  for (const el of document.querySelectorAll('body *')) {
    const cs = getComputedStyle(el);
    if (cs.position !== 'fixed' && cs.position !== 'sticky') continue;
    const r = el.getBoundingClientRect();
    if (r.top <= 2 && r.height < 140) { el.style.position = 'relative'; } else { kill(el); }
  }
  // Photos and ads push the headline down on phones; hide them so logo, date, byline and headline sit together.
  document.querySelectorAll('img, picture, figure, video, svg[class*="illustration" i], aside, [class*="advert" i], [id*="advert" i], [class*="ad-slot" i], [class*="ad-unit" i], [class*="ad-container" i], [id^="ad-" i], [class^="ad-" i], [class*=" ad-" i], [class*="sponsor" i], [class*="credit" i]').forEach((el) => {
    if (el.closest('header') && (el.tagName === 'IMG' || el.tagName === 'svg' || el.tagName === 'SVG')) return; // keep the logo
    el.style.display = 'none';
  });
  for (const el of document.querySelectorAll('body *')) {
    if (/^\s*advertisement\s*$/i.test(el.textContent || '') && el.children.length === 0) {
      (el.parentElement || el).style.display = 'none';
    }
  }
  document.documentElement.style.overflow = 'auto';
  document.body.style.overflow = 'auto';
}
"""

# The article's main headline: the biggest-type h1/h2 in the top part of the page.
HEADLINE_JS = r"""
() => {
  let best = null, size = 0;
  for (const el of document.querySelectorAll('h1, h2')) {
    const r = el.getBoundingClientRect();
    if (r.height < 20 || r.width < 150 || r.top + window.scrollY > 2200) continue;
    const fs = parseFloat(getComputedStyle(el).fontSize);
    if (fs > size) { size = fs; best = el; }
  }
  if (!best) return null;
  const r = best.getBoundingClientRect();
  return { top: r.top + window.scrollY, bottom: r.bottom + window.scrollY };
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
    """The top of the article as a phone shows it: outlet logo, headline, byline and date, edge to edge.

    Needs Playwright (pip install playwright); it uses your Google Chrome, or `playwright install chromium`.
    """
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return False
    try:
        with sync_playwright() as p:
            b = _launch(p)
            pg = b.new_page(
                viewport={"width": 430, "height": 932}, device_scale_factor=3, is_mobile=True, has_touch=True,
                user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1",
            )
            pg.goto(url, wait_until="domcontentloaded", timeout=45000)
            pg.wait_for_timeout(2500)
            pg.evaluate(CLEAN_JS)
            pg.wait_for_timeout(300)
            h = pg.evaluate(HEADLINE_JS)
            if not h:
                b.close()
                return False
            # From the top of the page (logo) through the headline and the byline/date under it.
            bottom = h["bottom"] + 50
            top = 0 if h["top"] < 700 else h["top"] - 260  # skip a tall hero image above the headline
            pg.screenshot(path=str(out), full_page=True, clip={"x": 0, "y": top, "width": 430, "height": min(820, bottom - top)})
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
