"""Source assets for the on-screen proof: the article's exact headline and date, the outlet's logo, the article's
lead image (the media inset), and the company's logo (the map callout).

The headline card is rebuilt in Remotion from these, not screenshotted, so it is always clean and legible.
"""
import calendar
import mimetypes
import io
import re
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from .config import user_agent

# Wire/stock agency photos: usually generic (a keyboard with a $ key) and licensed per use, so no inset.
STOCK = re.compile(r"getty|shutterstock|istock|alamy|adobestock|reuters|apnews|/ap-photo|dreamstime|123rf", re.I)

EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/gif": ".gif", "image/svg+xml": ".svg"}


def _get(cfg, url: str, **kw):
    return requests.get(url, headers={"User-Agent": "Mozilla/5.0 " + user_agent(cfg)}, timeout=30, **kw)


def _soup(cfg, url: str):
    try:
        r = _get(cfg, url)
        r.raise_for_status()
        return BeautifulSoup(r.text, "html.parser"), r.url
    except Exception:
        return None, url


def _meta(soup, *names) -> str:
    for n in names:
        t = soup.find("meta", attrs={"property": n}) or soup.find("meta", attrs={"name": n})
        if t and t.get("content"):
            return t["content"].strip()
    return ""


def _icon(soup, base: str) -> str:
    """The site's own square icon: apple-touch-icon first (large PNG), then the biggest declared icon."""
    best, size = "", -1
    for link in soup.find_all("link", href=True):
        rel = " ".join(link.get("rel") or []).lower()
        if "icon" not in rel:
            continue
        m = re.match(r"(\d+)x\d+", link.get("sizes") or "")
        s = int(m[1]) if m else (180 if "apple" in rel else 16)
        if link["href"].lower().endswith(".ico"):
            s = min(s, 32)
        if s > size:
            best, size = urljoin(base, link["href"]), s
    return best or urljoin(base, "/apple-touch-icon.png")


def metadata(cfg, url: str) -> dict:
    """Title, outlet, publish date, lead image and icon from the article page's own tags."""
    soup, final = _soup(cfg, url)
    if not soup:
        return {}
    title = _meta(soup, "og:title", "twitter:title") or (soup.title.string.strip() if soup.title and soup.title.string else "")
    # Many outlets append their name to og:title ("... | TechCrunch"); the card already shows the outlet.
    site = _meta(soup, "og:site_name")
    title = re.sub(r"\s+[|\u2013\u2014-]\s+[^|\u2013\u2014-]{2,40}$", "", title) if re.search(r"\s[|\u2013\u2014-]\s", title) and (not site or title.rstrip().lower().endswith(site.lower()) or "|" in title) else title
    date = _meta(soup, "article:published_time", "og:published_time", "date", "parsely-pub-date")
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", date or "")
    if m:
        date = f"{calendar.month_abbr[int(m[2])]} {int(m[3])}, {m[1]}"
    image = _meta(soup, "og:image", "twitter:image")
    return {
        "title": title,
        "published": date,
        "site": site,
        "image": urljoin(final, image) if image else "",
        "image_alt": _meta(soup, "og:image:alt", "twitter:image:alt"),
        "icon": _icon(soup, final),
    }


def download(cfg, url: str, out_stem: Path, min_bytes: int = 400) -> Path | None:
    """Save an image next to the episode; None if it isn't an image or is a tiny placeholder."""
    if not url:
        return None
    try:
        r = _get(cfg, url)
        r.raise_for_status()
    except Exception:
        return None
    ctype = r.headers.get("content-type", "").split(";")[0].strip().lower()
    ext = EXT.get(ctype) or mimetypes.guess_extension(ctype or "") or Path(urlparse(url).path).suffix
    if not ctype.startswith("image/") or len(r.content) < min_bytes:
        return None
    if (ext or "").lower() not in (".jpg", ".jpeg", ".png", ".webp", ".gif", ".svg"):
        # A favicon.ico (9 Mothers, Dec 11) stopped the render: the page could not load it. Keep only formats the
        # renderer reads, converting anything else Pillow can open (an icon's largest size) to PNG.
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(r.content))
            if getattr(im, "ico", None):
                im = im.ico.getimage(max(im.ico.sizes()))
            out = out_stem.with_suffix(".png")
            im.convert("RGBA").save(out, "PNG")
            return out
        except Exception:
            return None
    out = out_stem.with_suffix(ext)
    out.write_bytes(r.content)
    return out


def _logo_like(url: str, path) -> bool:
    """True for a logo or wordmark: 'logo' in the address, a vector file, or a banner-wide picture."""
    if "logo" in urlparse(url or "").path.lower() or str(path).lower().endswith(".svg"):
        return True
    try:
        from PIL import Image
        with Image.open(path) as im:
            w, h = im.size
        return h > 0 and w / h >= 2.4
    except Exception:
        return False


def attach(cfg, ep: dict, log=print) -> dict:
    """Fill ep.source (title, date, logo, image) and ep.company.logo, saving images under public/episodes/<id>/."""
    public = Path(cfg["render"]["video_dir"]) / "public"
    folder = public / "episodes" / ep["id"]
    folder.mkdir(parents=True, exist_ok=True)
    rel = lambda p: p.relative_to(public).as_posix()  # noqa: E731
    src = ep["source"]
    src.pop("shot", None)

    if ep.get("format") == "breakdown":
        # A YouTube watch page gives "- YouTube" as its title and a blank icon; the card uses the feed's own title
        # and the channel's initials, and nothing is taken from the video.
        bd = ep.get("breakdown", {})
        src["title"] = bd.get("title") or src.get("title", "")
        if bd.get("published"):
            src.setdefault("published", bd["published"])
        meta = {}
    else:
        meta = metadata(cfg, src["url"])
    if meta.get("title"):
        src["title"] = meta["title"]  # exactly as published
    if meta.get("published"):
        src.setdefault("published", meta["published"])
    if not meta and ep.get("format") != "breakdown":
        log("  source page unreachable; the card uses the stored title")

    if (p := download(cfg, meta.get("icon", ""), folder / "outlet")):
        src["logo"] = rel(p)
    image = meta.get("image", "")
    if ep.get("format") == "breakdown" and image:
        # The breakdown's source is a YouTube video: its thumbnail is the channel's artwork, so the card shows the
        # credited title only, never a picture taken from the video.
        log("  breakdown: no inset from the source video")
        image = ""
    if STOCK.search(image):
        log(f"  skipped stock photo for the inset: {image}")
        image = ""
    p = download(cfg, image, folder / "image", 5000) if cfg["render"].get("media_inset", True) else None
    if p and _logo_like(image, p):
        # A logo or wordmark (Edgerun, Dec 13: YC's bookface logo) gets cropped to a cover photo and its text is cut
        # off at both edges. The company logo already has its own slot, so the card goes without the inset.
        log(f"  skipped a logo for the inset: {image.split('?')[0][:120]}")
        p.unlink(missing_ok=True)
        p = None
    if p:
        src["image"] = rel(p)
        log(f"  media inset: {meta['image'].split('?')[0]}")
    else:
        src.pop("image", None)

    site = (ep["company"].get("site") or "").strip()
    if site:
        base = site if site.startswith("http") else f"https://{site}"
        soup, final = _soup(cfg, base)
        icon = _icon(soup, final) if soup else urljoin(base, "/apple-touch-icon.png")
        if (p := download(cfg, icon, folder / "company")):
            ep["company"]["logo"] = rel(p)
            log(f"  company logo: {icon}")
    return ep
