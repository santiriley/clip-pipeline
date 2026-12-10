"""Capital Map CLI. Run from the capitalmap/ folder.

  python -m capmap check-feeds        # which news feeds answer, and how many funding stories each has
  python -m capmap fetch              # pull new funding stories into data/inbox.jsonl
  python -m capmap add URL            # put one story you found yourself in the inbox
  python -m capmap draft              # pick today's best stories and write episode drafts
  python -m capmap daily              # fetch + portfolio snapshots + draft (what the morning schedule runs)
  python -m capmap check-funds        # which fund portfolio pages answer, and how many companies each lists
  python -m capmap list               # drafts and their status
  python -m capmap show ID            # rewrite the review file after you edit a draft's JSON
  python -m capmap approve ID         # mark a draft ready
  python -m capmap reject ID
  python -m capmap make ID            # approved draft -> narration -> video -> Postiz draft
  python -m capmap digest             # today's drafts, numbered (the GitHub issue body)
  python -m capmap approve-digest "approve 1 3"   # approve, make and send those
  python -m capmap integrations       # Postiz channel ids
  python -m capmap render ID --silent # preview a video without narration (no ElevenLabs needed)
  python -m capmap sample             # narrate + render the bundled Baseten sample (tests your voice setup)
  python -m capmap preview ID         # rewrite a past deal with today's writer, narrate, render, upload (never posts)
  python -m capmap preview --yc       # same for a fresh "Explaining this YC startup" episode
  python -m capmap yc                 # draft an "Explaining this YC startup" episode now (normally Thursdays)
  python -m capmap money-map          # draft today's Money Map from the curated list (never posts by itself)
  python -m capmap customer validate briefs/example.yaml   # check a paying founder's brief (no API keys needed)
  python -m capmap customer script briefs/example.yaml     # Claude writes the script from the brief (review it)
  python -m capmap customer render briefs/example.yaml     # narrate + render that script; never posts unless --post
"""
import argparse
import csv
import json
import re
from datetime import datetime
from pathlib import Path

from . import config, fetch, write



def log(msg: str) -> None:
    print(msg, flush=True)


def _set_status(cfg, ep_id: str, status: str) -> dict:
    d = write.load_draft(cfg, ep_id)
    d["review"]["status"] = status
    write.save_draft(cfg, d["episode"], d["review"])
    return d


LEDGER_FIELDS = ["logged_at", "episode", "video", "scheduled_for", "postiz_post_ids", "status",
                 "kind", "slot_local", "platform_times", "cta", "format"]

# Videos that count toward posting.max_videos_per_day. Carousels are slides, not a video slot.
VIDEO_KINDS = {"deal", "yc", "roundup", "investor-map", "money_map"}


def kind_of(ep_id: str) -> str:
    """deal / yc / roundup / investor-map / money_map / carousel, from the episode id."""
    if ep_id.endswith("-carousel"):
        return "carousel"
    if "-money-map-" in ep_id:
        return "money_map"
    if "-investor-map" in ep_id:
        return "investor-map"
    if re.search(r"(^|-)roundup$", ep_id) or "-roundup-" in ep_id:
        return "roundup"
    if re.match(r"\d{4}-\d{2}-\d{2}-yc-", ep_id):
        return "yc"
    return "deal"


def _rows(cfg) -> list[dict]:
    p = cfg["work_dir"] / "ledger.csv"
    if not p.exists():
        return []
    with p.open() as f:
        return list(csv.DictReader(f))


def _ledger(cfg, row: dict) -> None:
    p = cfg["work_dir"] / "ledger.csv"
    header = LEDGER_FIELDS
    if p.exists():
        with p.open() as f:
            header = next(csv.reader(f), [])
    if header != LEDGER_FIELDS:
        rows = _rows(cfg)
        # Older ledgers have fewer columns: rewrite once with the full header (old rows keep blanks).
        with p.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=LEDGER_FIELDS, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
    new = not p.exists()
    with p.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LEDGER_FIELDS, extrasaction="ignore")
        if new:
            w.writeheader()
        kind = kind_of(row.get("episode", ""))
        base = {"logged_at": datetime.now().isoformat(timespec="seconds"), "kind": kind, **row}
        if not base.get("format") and (base.get("kind") or kind) in ("investor-map", "money_map"):
            base["format"] = base.get("kind") or kind
        w.writerow(base)


def _live(cfg) -> list[dict]:
    """Ledger rows whose posts are still scheduled or out (not deleted by a remake)."""
    rows = _rows(cfg)
    gone = {r["postiz_post_ids"] for r in rows if r.get("status") == "deleted"}
    return [r for r in rows if r.get("scheduled_for") and r.get("postiz_post_ids") not in gone]


def _taken(cfg) -> set[str]:
    out = set()
    for r in _live(cfg):
        out.add(r["scheduled_for"])
        out |= set(_platform_times(r).values())
    return out


def _platform_times(r: dict) -> dict[str, str]:
    try:
        return json.loads(r.get("platform_times") or "{}")
    except ValueError:
        return {}


def _taken_by_platform(cfg) -> dict[str, set[str]]:
    out: dict[str, set[str]] = {}
    for r in _live(cfg):
        for name, t in _platform_times(r).items():
            out.setdefault(name, set()).add(t)
    return out


def _rotation(cfg, kind: str) -> int:
    """How many videos of this kind have been scheduled: the posting-time test's position for the next one."""
    return sum(1 for r in _live(cfg) if (r.get("kind") or kind_of(r.get("episode", ""))) == kind)


def _videos_per_day(cfg, tz: str) -> dict:
    """{local date: deal + yc + roundup + investor-map + money_map videos already scheduled that day}."""
    from zoneinfo import ZoneInfo
    out: dict = {}
    for r in _live(cfg):
        if (r.get("kind") or kind_of(r.get("episode", ""))) not in VIDEO_KINDS:
            continue
        try:
            d = datetime.fromisoformat(r["scheduled_for"]).astimezone(ZoneInfo(tz)).date()
        except ValueError:
            continue
        out[d] = out.get(d, 0) + 1
    return out


def _per_day(cfg, kind: str, tz: str) -> dict:
    """{local date: videos of this kind already scheduled that day}."""
    from zoneinfo import ZoneInfo
    out: dict = {}
    for r in _live(cfg):
        if (r.get("kind") or kind_of(r.get("episode", ""))) != kind:
            continue
        try:
            d = datetime.fromisoformat(r["scheduled_for"]).astimezone(ZoneInfo(tz)).date()
        except ValueError:
            continue
        out[d] = out.get(d, 0) + 1
    return out


def time_plan(cfg, kind: str, slots: list[str]) -> tuple[list[str], str, int | None, dict]:
    """(slots, timezone, rotation, per-platform lists) for the next video of `kind`. With posting.time_test.enabled,
    the test's candidate times for the kind replace the fixed slots and rotate one step per video."""
    posting = cfg["posting"]
    tt = posting.get("time_test") or {}
    if kind == "money_map":
        from .money_map import settings as money_settings
        s = money_settings(cfg)
        if tt.get("enabled"):
            lists = {name: v for name, v in (tt.get("platforms") or {}).items() if isinstance(v, list) and v}
            return s["slots_cr"], s["timezone_cr"], _rotation(cfg, kind), lists
        return s["slots_et"], posting.get("timezone", "UTC"), None, {}
    if not tt.get("enabled") or not tt.get(kind):
        return slots, posting.get("timezone", "UTC"), None, {}
    lists = {name: v for name, v in (tt.get("platforms") or {}).items() if isinstance(v, list) and v}
    return tt[kind], tt.get("timezone", posting.get("timezone", "UTC")), _rotation(cfg, kind), lists


def unschedule(cfg, ep_id: str) -> int:
    """Delete an episode's scheduled Postiz posts (for a remake) and free their slot. Returns posts deleted."""
    from .postiz import Postiz
    p = cfg["work_dir"] / "ledger.csv"
    if not p.exists():
        return 0
    with p.open() as f:
        rows = list(csv.DictReader(f))
    gone = {r["postiz_post_ids"] for r in rows if r.get("status") == "deleted"}
    live = [r for r in rows if r.get("episode") == ep_id and r.get("postiz_post_ids") and r["postiz_post_ids"] not in gone]
    posting = cfg["posting"]
    api = Postiz(posting["api_url"], posting["api_key"])
    n = 0
    for r in live:
        for pid in r["postiz_post_ids"].split(","):
            api.delete(pid.strip())
            n += 1
        _ledger(cfg, {"episode": ep_id, "video": r.get("video", ""), "scheduled_for": "",
                      "postiz_post_ids": r["postiz_post_ids"], "status": "deleted"})
        log(f"  remake {ep_id}: deleted the posts scheduled for {r.get('scheduled_for')}")
    return n


def _report_length(ep: dict) -> None:
    secs = sum(s.get("durationSec") or 0 for s in ep["scenes"])
    long = secs > 58 and ep.get("format") not in ("roundup", "money_map")
    note = "  (over 58s: trim it, viewers drop off)" if long else ""
    if ep.get("format") == "money_map" and secs and not (75 <= secs <= 90):
        note = "  (Money Map target is 75-90s)"
    log(f"  narration: {secs:.1f}s{note}")


def phone_caption(cfg, ep: dict) -> str:
    """Caption for posting by hand: the hook, the deal in one line, the credit, hashtags."""
    d = ep["deal"]
    leads = [i["name"] for i in ep["investors"] if i["lead"]]
    line = f"{ep['company']['name']} raised {d['amount']} ({d['round']})"
    if d.get("valuation"):
        line += f" at {d['valuation']}"
    if leads:
        line += f", led by {' + '.join(leads)}"
    tags = " ".join(cfg["posting"].get("hashtags", []))
    outlet = re.sub(r" \(.*\)$", "", ep["source"]["name"])  # "AlleyWatch (NYC daily funding report)" -> "AlleyWatch"
    return (
        f"{ep['headline']}\n\n{line}.\n\n{ep['take']}\n\n"
        f"Source: {outlet}\n"
        f"Not investment advice. AI voice.\n\n{tags}\n"
    )


def save_for_phone(cfg, ep: dict, video: Path) -> None:
    """No Postiz yet: put the video and a ready-to-paste caption on the Desktop to post from the phone."""
    import shutil
    # One folder per day: ~/Desktop/Capital Map/posts/YYYY-MM-DD/ (episode ids start with the date).
    import re
    m = re.match(r"\d{4}-\d{2}-\d{2}", ep["id"])
    day = m.group(0) if m else __import__("datetime").date.today().isoformat()
    out = Path.home() / "Desktop" / "Capital Map" / "posts" / day
    out.mkdir(parents=True, exist_ok=True)
    shutil.copy2(video, out / video.name)
    (out / f"{ep['id']}.txt").write_text(phone_caption(cfg, ep))
    _ledger(cfg, {"episode": ep["id"], "video": str(video), "scheduled_for": "", "postiz_post_ids": "", "status": "manual"})
    log(f"  ready to post by hand: {out / video.name} + {ep['id']}.txt")


def cmd_post(cfg, ep: dict, video: Path, first_comment: str = "") -> None:
    if ep.get("format") == "investor-map":
        from .investor_map import publish
        return publish(cfg, ep, video, first_comment, log, _schedule, len(_live(cfg)))
    if ep.get("format") == "money_map":
        from .money_map import publish
        return publish(cfg, ep, video, first_comment, log, _schedule, len(_live(cfg)))
    if not cfg["posting"].get("api_key"):
        return save_for_phone(cfg, ep, video)
    posting = cfg["posting"]
    if ep.get("format") == "roundup":
        from .roundup import caption as roundup_caption
        from .roundup import nice
        title = f"{nice(ep.get('title') or 'The last 24 hours in VC')} ({ep['date']})"
        caption = roundup_caption(cfg, ep)
        slots, label = posting.get("roundup_slots", ["17:30"]), "Last 24 hours"
    else:
        from .postiz import build_caption
        if ep.get("format") == "yc":
            title = f"Explaining this YC startup: {ep['company']['name']} ({ep['deal']['round']})"
            slots, label = posting.get("yc_slots", ["10:30"]), ep["company"]["name"]
        else:
            title = f"{ep['company']['name']} raised {ep['deal']['amount']}. Here's who wrote the checks."
        q = f"\n\n{ep['question']} Yes or no?" if ep.get("question") else ""
        caption = build_caption(f"{ep['headline']}. Source: {ep['source']['name']}.{q}", posting)
        if ep.get("format") != "yc":
            slots, label = posting.get("slots", ["19:30"]), ep["company"]["name"]
    from . import captions as cta
    caption, variant = cta.apply(posting, caption, len(_live(cfg)))
    c = cta.settings(posting)
    comments = {n: first_comment for n in c["first_comment_platforms"]} if first_comment and c["enabled"] else None
    from .tags import captions_by_platform
    try:  # tagging is a bonus; never let a website fetch stop the post
        per_platform = captions_by_platform(cfg, ep, caption, log)
    except Exception as e:
        log(f"  tags skipped: {e}")
        per_platform = {}
    _schedule(cfg, ep["id"], [video], caption, title, slots, label, extra={"cta": variant}, comments=comments,
              captions=per_platform or None)


def _schedule(cfg, ep_id: str, files: list[Path], caption: str, title: str, slots: list[str], label: str,
              only: set[str] | None = None, captions: dict[str, str] | None = None, extra: dict | None = None,
              comments: dict[str, str] | None = None) -> None:
    """Upload once, then one Postiz create per distinct posting time (normally one for every platform).
    `captions` overrides the caption per platform name; `comments` adds the account's first comment per platform
    name; `extra` adds ledger columns."""
    from zoneinfo import ZoneInfo
    from .postiz import Postiz, build_body, group_times, next_slot, platform_times
    posting = cfg["posting"]
    api = Postiz(posting["api_url"], posting["api_key"])
    kind = kind_of(ep_id)
    slots, tz, rotation, lists = time_plan(cfg, kind, slots)
    from .investor_map import settings as investor_settings
    from .investor_map import slot_budget
    budget_posting = dict(posting)
    if kind == "money_map":
        from .money_map import settings as money_settings
        per = money_settings(cfg)["per_day"]
        budget_posting["money_map_per_day"] = 0 if per is None else per
    # The raised cap follows the investor-map weekdays, so a change to those days moves the cap with them.
    budget_posting.setdefault("investor_map_cap_days", list(investor_settings(cfg)["days"]))
    per_day, day_counts = slot_budget(budget_posting, kind, _per_day(cfg, kind, tz), _videos_per_day(cfg, tz))
    when = next_slot(slots, tz, _taken(cfg), rotation, per_day=per_day, day_counts=day_counts,
                     min_gap_minutes=posting.get("min_gap_minutes", 0))
    names = [n for n, p in posting.get("platforms", {}).items() if p.get("integration_id")
             and (not only or p.get("settings", {}).get("__type", n) in only)]
    times = platform_times(when, names, lists, tz, rotation or 0, _taken_by_platform(cfg)) if lists else {n: when for n in names}
    media = [api.upload(f) for f in files]
    ids = []
    for t, group in group_times(times):
        res = api.create(build_body(media, caption, title, t, posting, only=only, names=group, captions=captions,
                                    comments=comments))
        ids += [str(r.get("postId")) for r in res] if isinstance(res, list) else [str(res)]
    local = when.astimezone(ZoneInfo(tz))
    _ledger(cfg, {"episode": ep_id, "video": str(files[0]), "scheduled_for": when.isoformat(), "postiz_post_ids": ",".join(ids),
                  "status": posting.get("mode", "draft"), "slot_local": f"{local:%a %H:%M} {tz}",
                  "platform_times": json.dumps({n: t.isoformat() for n, t in sorted(times.items())}), **(extra or {})})
    log(f"  Postiz {posting.get('mode', 'draft')} for {when:%a %b %d %H:%M}{' (time test: ' + f'{local:%H:%M} {tz})' if rotation is not None else ''} ({','.join(ids)})")
    for n, t in sorted(times.items()):
        if t != when:
            log(f"    {n}: {t:%a %b %d %H:%M}")
    if media and media[0].get("path"):
        log(f"  preview {label}: {media[0]['path']}")


def post_carousel(cfg, ep: dict) -> None:
    """Static slides of the same deal for Instagram, Facebook and X, at their own slot. Never blocks the video."""
    posting = cfg["posting"]
    if not posting.get("carousels", True) or not posting.get("api_key"):
        return
    from .postiz import IMAGE_PLATFORMS
    from .render import render_slides
    try:
        slides = render_slides(cfg, ep, log)
        caption = phone_caption(cfg, ep).replace("AI voice.", "").replace("Not investment advice. ", "Not investment advice.")
        _schedule(cfg, ep["id"] + "-carousel", slides, caption, ep["headline"], posting.get("carousel_slots", ["10:30", "15:30"]),
                  f"{ep['company']['name']} slides", only=IMAGE_PLATFORMS)
    except Exception as e:
        log(f"  carousel failed (video unaffected): {e}")


def main() -> None:
    ap = argparse.ArgumentParser(prog="capmap", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check-feeds", "check-funds", "portfolios", "fetch", "draft", "daily", "list", "sample", "yc"):
        sub.add_parser(name)
    sub.add_parser("investor-map", help="draft a 'Who writes the first checks' video from fetched seed and Series A deals")
    mm = sub.add_parser("money-map", help="draft today's Money Map from the curated topic list (nothing is posted)")
    mm.add_argument("--brief", default="", help="one historic brief under briefs/, instead of the next catalog topic")
    a = sub.add_parser("add")
    a.add_argument("url")
    a.add_argument("--title", default="")
    for name in ("show", "approve", "reject", "make"):
        sub.add_parser(name).add_argument("id")
    sub.add_parser("digest", help="today's drafts as numbered markdown (for the GitHub issue)").add_argument("--out", default="")
    ad = sub.add_parser("approve-digest", help="'approve 1 3' from the digest: approve, make and send those")
    ad.add_argument("comment")
    ad.add_argument("--day", default="", help="digest date, YYYY-MM-DD (from the issue title)")
    sub.add_parser("preview-roundup", help="test render of a roundup draft (latest if no id); uploads, never posts").add_argument("id", nargs="?", default="")
    sub.add_parser("integrations", help="list Postiz channel ids for config / repo variables")
    pv = sub.add_parser("preview", help="test render of the current writer + template; uploads the MP4, never posts")
    pv.add_argument("id", nargs="?", default="")
    pv.add_argument("--yc", action="store_true")
    pv.add_argument("--yc-company", default="", help="with --yc: this company (name or YC slug) instead of a fresh pick")
    r = sub.add_parser("render")
    r.add_argument("id")
    r.add_argument("--silent", action="store_true", help="skip narration; captions use estimated timing")
    cu = sub.add_parser("customer", help="customer deal mode: a founder's brief replaces the news pick (see briefs/README.md)")
    cu.add_argument("action", choices=["validate", "script", "render"])
    cu.add_argument("brief", help="brief file (YAML or JSON), e.g. briefs/example.yaml")
    cu.add_argument("--silent", action="store_true", help="render: skip narration (no ElevenLabs credits)")
    cu.add_argument("--rewrite", action="store_true", help="render: write a fresh script even if one is saved")
    cu.add_argument("--post", action="store_true", help="render: ALSO schedule it on the public channels (off by default)")
    args = ap.parse_args()
    if args.cmd == "customer" and args.action == "validate":  # no config or API keys needed
        return validate_brief(args.brief)
    cfg = config.load(args.config)

    if args.cmd == "check-feeds":
        fetch.check_feeds(cfg, log)
    elif args.cmd == "check-funds":
        from . import portfolio
        portfolio.check(cfg, log)
    elif args.cmd == "portfolios":
        from . import portfolio
        log(f"{portfolio.leads(cfg, portfolio.snapshot(cfg, log), log)} leads from new portfolio companies")
    elif args.cmd == "fetch":
        log(f"{fetch.fetch(cfg, log)} new funding stories")
    elif args.cmd == "add":
        log(f"added {fetch.add_url(cfg, args.url, args.title)['id']}")
    elif args.cmd in ("draft", "daily"):
        if args.cmd == "daily":
            fetch.fetch(cfg, log)
            from . import portfolio
            try:  # portfolio tracking is a bonus lead source; never let it stop the morning drafts
                portfolio.leads(cfg, portfolio.snapshot(cfg, log), log)
            except Exception as e:
                log(f"  portfolio tracking failed: {e}")
        eps = write.draft_day(cfg, log)
        if args.cmd == "daily":
            from . import yc
            if yc.due(cfg):
                try:  # the weekly YC explainer is extra; never let it stop the deal drafts
                    if yc.draft(cfg, log):
                        log("YC explainer drafted")
                except Exception as e:
                    log(f"  YC explainer failed: {e}")
            from . import roundup
            try:  # the 24h reel is extra; never let it stop the deal drafts
                roundup.draft(cfg, log)
            except Exception as e:
                log(f"  roundup failed: {e}")
            from . import investor_map
            if investor_map.due(cfg):
                try:  # the sector map is extra; never let it stop the deal drafts
                    investor_map.draft(cfg, log)
                except Exception as e:
                    log(f"  investor map failed: {e}")
            from . import money_map
            if money_map.due(cfg):
                try:  # the curated puzzle is extra; never let it stop the deal drafts
                    money_map.draft(cfg, log)
                except Exception as e:
                    log(f"  money map failed: {e}")
        for ep in eps:
            log(f"draft ready: {cfg['work_dir'] / 'drafts' / (ep['id'] + '.md')}")
        if not eps:
            log("no drafts today")
    elif args.cmd == "yc":
        from . import yc
        ep = yc.draft(cfg, log)
        log(f"draft ready: {cfg['work_dir'] / 'drafts' / (ep['id'] + '.md')}" if ep else "no YC explainer")
    elif args.cmd == "investor-map":
        from . import investor_map
        ep = investor_map.draft(cfg, log)
        log(f"draft ready: {cfg['work_dir'] / 'drafts' / (ep['id'] + '.md')}" if ep else "no investor map")
    elif args.cmd == "money-map":
        from . import money_map
        topic = None
        if args.brief:
            topics = money_map.load_topics(args.brief)
            if len(topics) != 1:
                raise SystemExit(f"{args.brief}: pass one historic brief, not a list of {len(topics)}")
            topic = topics[0]
        ep = money_map.draft(cfg, log, topic=topic)
        log(f"draft ready: {cfg['work_dir'] / 'drafts' / (ep['id'] + '.md')}" if ep else "no money map")
    elif args.cmd == "list":
        for j in sorted((cfg["work_dir"] / "drafts").glob("*.json"), reverse=True):
            d = json.loads(j.read_text())
            e = d["episode"]
            log(f"{d['review']['status']:<9} {e['id']:<40} {e['deal']['amount']:>7} {e['deal']['round']}")
    elif args.cmd == "show":
        d = write.load_draft(cfg, args.id)
        write.save_draft(cfg, d["episode"], d["review"])
        log(str(write.draft_paths(cfg, args.id)[1]))
    elif args.cmd == "approve":
        _set_status(cfg, args.id, "approved")
        log(f"approved. Next: python -m capmap make {args.id}")
    elif args.cmd == "reject":
        _set_status(cfg, args.id, "rejected")
    elif args.cmd == "render":
        from .render import render
        ep = write.load_draft(cfg, args.id)["episode"]
        if args.silent:
            ep = {**ep, "scenes": [{k: v for k, v in s.items() if k not in ("audio", "words", "durationSec")} for s in ep["scenes"]]}
        if ep.get("format") not in ("investor-map", "money_map") and not ep["source"].get("logo") and not ep["source"].get("image"):
            from .sourceshot import attach
            ep = attach(cfg, ep, log)
        log(str(render(cfg, ep, log)))
    elif args.cmd == "sample":
        from .render import render
        from .tts import narrate
        from .sourceshot import attach
        ep = json.loads((Path(cfg["render"]["video_dir"]) / "sample-episode.json").read_text())
        ep["id"] = "sample-" + ep["id"]
        ep = attach(cfg, narrate(cfg, ep, log), log)
        _report_length(ep)
        log(str(render(cfg, ep, log)))
    elif args.cmd == "make":
        make(cfg, args.id)
    elif args.cmd == "digest":
        from . import digest
        md, _ = digest.build(cfg)
        if args.out:
            Path(args.out).write_text(md)
        log(md)
    elif args.cmd == "approve-digest":
        from . import digest
        nums = digest.parse(args.comment)
        if nums is None:
            raise SystemExit("Reply with `approve 1 3` or `skip`.")
        day = args.day or None
        ids = digest.resolve(cfg, nums, day) if nums else []
        remake = args.comment.strip().lower().startswith("remake")
        if not remake:
            digest.reject_rest(cfg, ids, day)
        for ep_id in ids:
            if remake:  # take the scheduled version down first, so the new one gets its slot
                unschedule(cfg, ep_id.split(":", 1)[1] if ep_id.startswith("roundup:") else ep_id)
            if ep_id.startswith("roundup:"):
                make_roundup(cfg, ep_id.split(":", 1)[1])
                continue
            _set_status(cfg, ep_id, "approved")
            make(cfg, ep_id)
        log(f"made: {', '.join(ids) or 'nothing (skipped)'}")
    elif args.cmd == "preview":
        preview(cfg, args.id, args.yc or bool(args.yc_company), args.yc_company)
    elif args.cmd == "preview-roundup":
        preview_roundup(cfg, args.id)
    elif args.cmd == "customer":
        customer(cfg, args.action, args.brief, silent=args.silent, rewrite=args.rewrite, post=args.post)
    elif args.cmd == "integrations":
        from .postiz import Postiz
        for i in Postiz(cfg["posting"]["api_url"], cfg["posting"]["api_key"]).integrations():
            log(f"{i.get('providerIdentifier', i.get('identifier', '?')):<22} {i.get('id')}  {i.get('name', '')}")


def preview(cfg, ep_id: str, yc_episode: bool = False, yc_company: str = "") -> None:
    """A full test of today's writer and template on real material: rewrite (or draft), narrate, render, then upload
    the MP4 to Postiz media for a tappable link. Nothing is scheduled; run without saving the data branch."""
    from .render import render
    from .sourceshot import attach
    from .tts import narrate
    if yc_episode:
        from . import yc
        ep = yc.draft(cfg, log, company=yc_company)
    else:
        d = write.load_draft(cfg, ep_id)
        item = next((i for i in fetch.load_inbox(cfg) if i["id"] == d["review"]["inbox_id"]), None)
        if not item:
            raise SystemExit(f"{ep_id}: its inbox story is gone")
        item = {**item, "company": d["episode"]["company"]["name"], "appeal": d["review"].get("appeal"),
                "lead_investor": next((i["name"] for i in d["episode"]["investors"] if i["lead"]), "")}
        ep = write.write_one(cfg, item, log)
    if not ep:
        raise SystemExit("preview: the writer produced no usable episode")
    rv = write.load_draft(cfg, ep["id"])["review"]
    log(f"script {ep['company']['name']}:")
    log(f"  on screen: {ep.get('hookText', '')}")
    for s in ep["scenes"]:
        log(f"  {s['kind'].upper()}: {s['narration']}")
    log(f"  question: {ep.get('question', '')}")
    log(f"  first comment: {rv.get('first_comment', '')}")
    ep = attach(cfg, narrate(cfg, ep, log), log)
    from .broll import plan as broll
    ep = broll(cfg, ep, log)
    _report_length(ep)
    video = render(cfg, ep, log)
    if cfg["posting"].get("api_key"):
        from .postiz import Postiz
        m = Postiz(cfg["posting"]["api_url"], cfg["posting"]["api_key"]).upload(video)
        log(f"preview {ep['company']['name']}{' (YC explainer)' if yc_episode else ''}: {m.get('path')}")
    else:
        log(f"preview saved: {video}")


def preview_roundup(cfg, rid: str = "") -> None:
    """Re-render a saved roundup draft (the latest by default) with today's template, b-roll and opener; upload only."""
    from . import roundup
    from .broll import plan_roundup
    from .render import render
    from .tts import narrate
    if not rid:
        files = sorted((cfg["work_dir"] / "roundups").glob("*.json"))
        if not files:
            raise SystemExit("preview-roundup: no roundup drafts")
        rid = files[-1].stem
    ep = roundup.refresh(roundup.load(cfg, rid)["episode"])
    ep["id"] = "preview-" + ep["id"]
    log(f"script roundup {rid}:")
    for s in ep["scenes"]:
        log(f"  {s['kind'].upper()}: {s['narration']}")
    ep = plan_roundup(cfg, narrate(cfg, ep, log), log)
    _report_length(ep)
    video = render(cfg, ep, log)
    if cfg["posting"].get("api_key"):
        from .postiz import Postiz
        m = Postiz(cfg["posting"]["api_url"], cfg["posting"]["api_key"]).upload(video)
        log(f"preview Last 24 hours: {m.get('path')}")
    else:
        log(f"preview saved: {video}")


def make(cfg, ep_id: str) -> None:
    from .render import render
    from .sourceshot import attach
    from .tts import narrate
    d = write.load_draft(cfg, ep_id)
    if d["episode"].get("format") in ("investor-map", "money_map"):
        if d["review"]["status"] != "approved":
            raise SystemExit(f"{ep_id} is '{d['review']['status']}'. Approve it first: python -m capmap approve {ep_id}")
        if d["episode"].get("format") == "money_map":
            from .money_map import produce
        else:
            from .investor_map import produce
        ep, video = produce(cfg, d, log)
        d["review"]["status"] = "approved"
        write.save_draft(cfg, ep, d["review"])
        cmd_post(cfg, ep, video, first_comment=d["review"].get("first_comment", ""))
        _set_status(cfg, ep_id, "posted")
        return
    if d["episode"].get("customer"):
        raise SystemExit(f"{ep_id} is a customer video, delivered privately. To also post it publicly: "
                         f"python -m capmap customer render {d['episode']['customer']['brief']} --post")
    if d["review"]["status"] != "approved":
        raise SystemExit(f"{ep_id} is '{d['review']['status']}'. Approve it first: python -m capmap approve {ep_id}")
    bad = [s for sc in d["episode"]["scenes"] for s in __import__("re").split(r"(?<=[.!?])\s+", sc["narration"])
           if write.META.search(s)]
    if bad:
        raise SystemExit(f"{ep_id} not made: narration talks about its source or sounds machine-written: {bad}")
    ep = attach(cfg, narrate(cfg, d["episode"], log), log)
    from .broll import plan as broll
    ep = broll(cfg, ep, log)
    _report_length(ep)
    write.save_draft(cfg, ep, d["review"])
    video = render(cfg, ep, log)
    cmd_post(cfg, ep, video, first_comment=d["review"].get("first_comment", ""))
    _set_status(cfg, ep_id, "posted")
    if d["review"].get("first_comment"):
        log(f"  first comment {ep['company']['name']}: {d['review']['first_comment']}")
    post_carousel(cfg, ep)


def validate_brief(path: str) -> None:
    from .money_map import load_topics, looks_historic
    if looks_historic(path):
        topics = load_topics(path)
        log(f"valid historic brief: {len(topics)} topic" + ("s" if len(topics) != 1 else ""))
        for t in topics:
            log(f"  {t.id}: {t.title} ({t.category}, {len(t.places)} places, {len(t.facts)} facts)")
        return
    from . import brief as cb
    b, p = cb.load(path)
    log(f"{p.name}: valid. {b.company.name}, {b.round.display()} {b.round.stage}, {len(b.investors)} investors, "
        f"{len(b.key_facts)} key facts. Draft id: {cb.episode_id(p)}")
    for w in b.warnings():
        log(f"  note: {w}")


def customer(cfg, action: str, path: str, silent: bool = False, rewrite: bool = False, post: bool = False) -> None:
    """Customer deal mode. `script`: Claude writes the episode from the brief and saves it for review.
    `render`: narrate (unless --silent), add logo + b-roll, render the MP4 to data/videos/. Posting only with --post."""
    from . import brief as cb
    from .render import render
    from .sourceshot import attach
    b, p = cb.load(path)
    for w in b.warnings():
        log(f"  note: {w}")
    ep_id = cb.episode_id(p)
    have = write.draft_paths(cfg, ep_id)[0].exists()
    if action == "script" or rewrite or not have:
        if action == "render" and not have:
            log(f"  no saved script for {ep_id}: writing one first")
        ep = cb.write_script(cfg, b, p, log)
        if not ep:
            raise SystemExit(f"{p.name}: no usable script (see the log above)")
        log(f"script {ep['company']['name']}:")
        log(f"  on screen: {ep.get('hookText', '')}")
        for s in ep["scenes"]:
            log(f"  {s['kind'].upper()}: {s['narration']}")
        log(f"  question: {ep.get('question', '')}")
        log(f"script ready: {write.draft_paths(cfg, ep_id)[1]}")
        if action == "script":
            log(f"Edit drafts/{ep_id}.json if needed, then: python -m capmap customer render {path}")
            return
    d = write.load_draft(cfg, ep_id)
    ep = d["episode"]
    bad = [s for sc in ep["scenes"] for s in re.split(r"(?<=[.!?])\s+", sc["narration"]) if write.META.search(s)]
    if bad:
        raise SystemExit(f"{ep_id} not rendered: narration talks about its source or sounds machine-written: {bad}")
    if silent:
        ep = {**ep, "scenes": [{k: v for k, v in s.items() if k not in ("audio", "words", "durationSec", "audioOffsetSec")}
                               for s in ep["scenes"]]}
    else:
        from .tts import narrate
        ep = narrate(cfg, ep, log)
    ep = cb.attach_logo(cfg, attach(cfg, ep, log), b, p, log)
    from .broll import plan as broll
    ep = broll(cfg, ep, log)
    _report_length(ep)
    d["review"]["status"] = "rendered"
    write.save_draft(cfg, ep, d["review"])
    video = render(cfg, ep, log)
    log(f"customer video: {video}")
    if not post:
        log("  not posted: customer videos go to the customer. Add --post to also schedule it on the public channels.")
        return
    posting = cfg["posting"]
    if not posting.get("api_key"):
        raise SystemExit("--post needs POSTIZ_API_KEY; the video is rendered but nothing was scheduled")
    title = f"{ep['company']['name']} raised {ep['deal']['amount']}. Here's who wrote the checks."
    _schedule(cfg, ep_id, [video], cb.customer_caption(cfg, ep), title,
              posting.get("customer_slots") or posting.get("slots", ["19:30"]), ep["company"]["name"])
    d["review"]["status"] = "posted"
    write.save_draft(cfg, ep, d["review"])


def make_roundup(cfg, rid: str) -> None:
    from . import roundup
    from .render import render
    from .tts import narrate
    d = roundup.load(cfg, rid)
    bad = [s for sc in d["episode"]["scenes"] for s in re.split(r"(?<=[.!?])\s+", sc["narration"]) if write.META.search(s)]
    if bad:
        raise SystemExit(f"{rid} not made: narration talks about its source or sounds machine-written: {bad}")
    ep = narrate(cfg, roundup.refresh(d["episode"]), log)
    from .broll import plan_roundup
    ep = plan_roundup(cfg, ep, log)
    _report_length(ep)
    d["review"]["status"] = "approved"
    roundup.save(cfg, ep, d["review"])
    video = render(cfg, ep, log)
    cmd_post(cfg, ep, video)
    d["review"]["status"] = "posted"
    roundup.save(cfg, ep, d["review"])

if __name__ == "__main__":
    main()
