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
  python -m capmap preview [ID]       # rewrite an unposted deal (newest if no id), narrate, render, upload (never posts)
  python -m capmap preview --yc       # same for the newest unposted YC draft, or a fresh candidate if none
  python -m capmap yc                 # draft an "Explaining this YC startup" episode now (normally Thursdays)
  python -m capmap customer validate briefs/example.yaml   # check a paying founder's brief (no API keys needed)
  python -m capmap customer script briefs/example.yaml     # Claude writes the script from the brief (review it)
  python -m capmap customer render briefs/example.yaml     # narrate + render that script; never posts unless --post
"""
import argparse
import csv
import json
import os
import re
from datetime import datetime
from pathlib import Path

from . import config, fetch, write
from .notes import skipped



def log(msg: str) -> None:
    print(msg, flush=True)


def _set_status(cfg, ep_id: str, status: str) -> dict:
    d = write.load_draft(cfg, ep_id)
    d["review"]["status"] = status
    write.save_draft(cfg, d["episode"], d["review"])
    return d


LEDGER_FIELDS = ["logged_at", "episode", "video", "scheduled_for", "postiz_post_ids", "status",
                 "kind", "slot_local", "platform_times", "cta", "format", "script_variant", "test_format",
                 "hook_variants"]

# Videos that count toward posting.max_videos_per_day. Ids ending in -carousel are old slide posts, not a video slot.
VIDEO_KINDS = {"deal", "yc", "roundup", "investor-map", "origin", "breakdown"}


def kind_of(ep_id: str) -> str:
    """deal / yc / breakdown / roundup / origin / investor-map / carousel, from the episode id."""
    if ep_id.endswith("-carousel"):
        return "carousel"
    if "-origin-" in ep_id:
        return "origin"
    if "-investor-map" in ep_id:
        return "investor-map"
    if re.search(r"(^|-)roundup$", ep_id) or "-roundup-" in ep_id:
        return "roundup"
    if re.match(r"\d{4}-\d{2}-\d{2}-breakdown-", ep_id):
        return "breakdown"
    if re.match(r"\d{4}-\d{2}-\d{2}-yc-", ep_id):
        return "yc"
    return "deal"


def _load_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def newest_unposted(cfg, kind: str, posted_ok: bool = False) -> dict | None:
    """Newest deal or YC draft that has not been posted or rejected (posted_ok: posted counts too, for previews).
    Customer videos are left out."""
    folder = cfg["work_dir"] / "drafts"
    if not folder.exists():
        return None
    rows = []
    for path in folder.glob("*.json"):
        d = _load_json(path)
        if not d:
            continue
        ep = d.get("episode") or {}
        if not ep.get("id") or ep.get("customer"):
            continue
        if d.get("review", {}).get("status") in (("rejected",) if posted_ok else ("posted", "rejected")):
            continue
        got = ep.get("format") or kind_of(ep["id"])
        if got != kind:
            continue
        rows.append((path.stat().st_mtime, ep["id"], d))
    if not rows:
        return None
    rows.sort()
    return rows[-1][2]


def newest_unposted_roundup(cfg, posted_ok: bool = False) -> str:
    """Id of the newest roundup draft that has not been posted or rejected (posted_ok: posted counts too), or ''."""
    folder = cfg["work_dir"] / "roundups"
    if not folder.exists():
        return ""
    rows = []
    for path in folder.glob("*.json"):
        d = _load_json(path)
        if not d or d.get("review", {}).get("status") in (("rejected",) if posted_ok else ("posted", "rejected")):
            continue
        rid = (d.get("episode") or {}).get("id") or path.stem
        rows.append((path.stat().st_mtime, rid))
    if not rows:
        return ""
    rows.sort()
    return rows[-1][1]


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
        if not base.get("format") and kind in ("investor-map", "origin"):
            base["format"] = kind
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
    """{local date: deal + yc + roundup + investor-map videos already scheduled that day}."""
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


def _as_list(v):
    if isinstance(v, str):
        try:
            v = json.loads(v or "null")
        except ValueError:
            return None
    return v


def move_posts(cfg, ep_ids: list[str], start_in: int, gap: int, dry: bool = False, files_dir: str = "data/videos",
               keep_time: bool = False, at: str = "") -> None:
    """Move already scheduled stories to new times, unchanged: same video, caption and settings on every channel.
    Story k goes `start_in` + k*`gap` minutes from now. New posts are made and checked first; only then are the
    old ones deleted, so a failure leaves the old schedule in place and nothing posts twice."""
    from datetime import timedelta, timezone
    from zoneinfo import ZoneInfo
    from .postiz import Postiz
    posting = cfg["posting"]
    api = Postiz(posting["api_url"], posting["api_key"])
    rows = _live(cfg)
    tz = ZoneInfo(next((r["slot_local"].split()[-1] for r in rows if r.get("episode") in ep_ids and r.get("slot_local")),
                       "America/Costa_Rica"))
    now = datetime.now(timezone.utc)
    plans = []
    for k, ep_id in enumerate(ep_ids):
        mine = [r for r in rows if r.get("episode") == ep_id and r.get("postiz_post_ids")]
        if len(mine) != 1:
            raise SystemExit(f"{ep_id}: expected one live ledger row, found {len(mine)}; nothing changed")
        row = mine[0]
        old_when = datetime.fromisoformat(row["scheduled_for"])
        if old_when <= now:
            raise SystemExit(f"{ep_id}: its time {old_when} has passed; nothing changed")
        first = datetime.fromisoformat(at) if at else now + timedelta(minutes=start_in)
        if first.tzinfo is None:
            first = first.replace(tzinfo=tz)
        if not keep_time and first <= now + timedelta(minutes=5):
            raise SystemExit(f"{ep_id}: new time {first} is too soon; nothing changed")
        when = old_when if keep_time else (first + timedelta(minutes=k * gap)).replace(second=0, microsecond=0)
        plans.append((ep_id, row, [i.strip() for i in row["postiz_post_ids"].split(",")], old_when, when))
    lo = min(p[3] for p in plans) - timedelta(days=1)
    hi = max(p[3] for p in plans) + timedelta(days=1)
    listed = {str(p.get("id")): p for p in api.list_posts(lo, hi)}
    if listed:
        sample = next(iter(listed.values()))
        log(f"  Postiz post fields: {sorted(sample)}")
    bodies, uploads = [], {}
    for ep_id, row, ids, old_when, when in plans:
        groups: dict[str, list] = {}
        for pid in ids:
            p = listed.get(pid)
            if not p:
                raise SystemExit(f"{ep_id}: post {pid} is not in Postiz's list; nothing changed")
            integ = (p.get("integration") or {}).get("id") or p.get("integrationId")
            media = [] if keep_time else _as_list(p.get("image")) or []  # a swap always takes the new files
            if not media:  # the public list leaves media out: re-upload the exact file this post was made from
                hv = json.loads(row.get("hook_variants") or "{}")
                v = next((k for k, e in hv.items() if pid in e.get("post_ids", [])), "a")
                f = Path(files_dir) / (f"{ep_id}.mp4" if v == "a" else f"{ep_id}-hook-{v}.mp4")
                if not f.exists():
                    raise SystemExit(f"{ep_id}: post {pid} needs {f.name}, which is not in {files_dir}; nothing changed")
                if dry:
                    media = [{"id": "dry", "path": f"(would upload) {f.name} {f.stat().st_size // 1024} KB"}]
                else:
                    if f not in uploads:
                        uploads[f] = api.upload(f)
                    media = [uploads[f]]
            settings = _as_list(p.get("settings")) or {}
            if not (integ and p.get("content") and media and all(m.get("path") for m in media)):
                raise SystemExit(f"{ep_id}: post {pid} is missing its channel, caption or video; nothing changed")
            groups.setdefault(str(p.get("group") or pid), []).append((pid, {
                "integration": {"id": integ},
                "value": [{"content": p["content"], "image": [{"id": m.get("id"), "path": m["path"]} for m in media]}],
                "settings": settings}))
            log(f"  {ep_id} {pid}: {settings.get('__type', '?')} {len(p['content'])} chars, video {media[0]['path'].rsplit('/', 1)[-1]}"
                f"{' (trial reel)' if settings.get('is_trial_reel') else ''}")
        items = [it for g in groups.values() for it in g]
        bodies.append((ep_id, row, [i for i, _ in items], when, {
            "type": posting.get("mode", "draft"),
            "date": when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
            "shortLink": False, "tags": [], "posts": [b for _, b in items]}))
        log(f"  {ep_id}: {old_when.astimezone(tz):%a %b %d %H:%M} -> {when.astimezone(tz):%a %b %d %H:%M} CR "
            f"({len(ids)} posts in {len(groups)} group(s))")
    if dry:
        log("  dry run: nothing changed")
        return
    for ep_id, row, old_ids, when, body in bodies:
        res = api.create(body)
        new_ids = [str(r.get("postId")) for r in res] if isinstance(res, list) else [str(res)]
        try:
            if len(new_ids) != len(old_ids):
                raise RuntimeError(f"Postiz made {len(new_ids)} posts for {len(old_ids)}")
            listed_now = {str(p.get("id")) for p in api.list_posts(now - timedelta(hours=1), hi)}
            missing = [n for n in new_ids if n not in listed_now]
            if missing:
                raise RuntimeError(f"new posts {missing} are not listed")
        except Exception as e:  # take the new ones back out so the old schedule stands alone
            for n in new_ids:
                api.delete(n)
            raise SystemExit(f"{ep_id}: {e}; new posts removed, old schedule kept")
        mapping = dict(zip(old_ids, new_ids))
        for pid in old_ids:
            api.delete(pid)
        _ledger(cfg, {"episode": ep_id, "video": row.get("video", ""), "scheduled_for": "",
                      "postiz_post_ids": row["postiz_post_ids"], "status": "deleted"})
        hv = row.get("hook_variants") or ""
        for o, n in mapping.items():
            hv = hv.replace(o, n)
        local = when.astimezone(tz)
        _ledger(cfg, {**{k: v for k, v in row.items() if k != "logged_at"},
                      "scheduled_for": local.isoformat(),
                      "postiz_post_ids": ",".join(mapping[i] for i in old_ids),
                      "slot_local": f"{local:%a %H:%M} {tz.key}",
                      "platform_times": json.dumps({n: local.isoformat() for n in json.loads(row.get("platform_times") or "{}")}),
                      "hook_variants": hv})
        log(f"  moved {ep_id} to {local:%a %b %d %H:%M} CR: new {','.join(new_ids)}; old posts deleted")
    after = {str(p.get("id")) for p in api.list_posts(lo, hi)}
    left = [i for _, _, ids, _, _ in plans for i in ids if i in after]
    log("  check: no old post is still listed" if not left else f"  CHECK: OLD POSTS STILL LISTED: {','.join(left)}")


def _report_length(ep: dict) -> None:
    secs = sum(s.get("durationSec") or 0 for s in ep["scenes"])
    limit = 80 if ep.get("scriptVariant") == "story-shape" else 58
    note = f"  (over {limit}s: trim it, viewers drop off)" if secs > limit and ep.get("format") != "roundup" else ""
    log(f"  narration: {secs:.1f}s{note}")


def cmd_post(cfg, ep: dict, video: Path, first_comment: str = "", hook_videos: list[dict] | None = None) -> None:
    if ep.get("format") == "investor-map":
        from .investor_map import publish
        return publish(cfg, ep, video, first_comment, log, _schedule, len(_live(cfg)))
    if not cfg["posting"].get("api_key"):
        raise SystemExit("POSTIZ_API_KEY is not set. The video is rendered; nothing was scheduled.")
    posting = cfg["posting"]
    if ep.get("format") == "roundup":
        from .roundup import caption as roundup_caption
        from .roundup import nice
        title = f"{nice(ep.get('title') or 'The last 24 hours in VC')} ({ep['date']})"
        caption = roundup_caption(cfg, ep)
        slots, label = posting.get("roundup_slots", ["17:30"]), "Last 24 hours"
    else:
        from .captions import closing_line, post_title, side_prompt, topic_hashtags, with_lines
        from .postiz import build_caption
        from .story import hashtags_for, marker_lines, youtube_description
        tagged = {**posting, "hashtags": topic_hashtags(ep) or hashtags_for(ep, posting)}
        if ep.get("format") == "yc":
            title = f"Explaining this YC startup: {ep['company']['name']} ({ep['deal']['round']})"
            slots, label = posting.get("yc_slots", ["10:30"]), ep["company"]["name"]
        elif ep.get("format") == "breakdown":
            title = f"The Breakdown: {ep['headline']} ({ep['deal']['round']})"
            slots = posting.get("breakdown_slots") or posting.get("yc_slots", ["10:30"])
            label = ep["company"]["name"]
        else:
            title = post_title(ep)
            if ep.get("format") == "origin":
                slots, label = posting.get("yc_slots", ["10:30"]), ep["company"]["name"]
        caption = build_caption(f"{ep['headline']}. Source: {ep['source']['name']}.{closing_line(ep)}", tagged)
        caption = with_lines(caption, [side_prompt(ep), *marker_lines(ep)])
        yt = with_lines(
            youtube_description(ep) + "\n\n" + " ".join(topic_hashtags(ep) or hashtags_for(ep, posting)),
            marker_lines(ep),
        )
        if ep.get("format") not in ("yc", "origin", "breakdown"):
            slots, label = posting.get("slots", ["19:30"]), ep["company"]["name"]
    from . import captions as cta
    caption, variant = cta.apply(posting, caption, len(_live(cfg)))
    yt, _ = cta.apply(posting, yt, len(_live(cfg))) if ep.get("format") != "roundup" else (None, "")
    c = cta.settings(posting)
    comments = {n: first_comment for n in c["first_comment_platforms"]} if first_comment and c["enabled"] else None
    from .tags import captions_by_platform
    try:  # tagging is a bonus; never let a website fetch stop the post
        per_platform = captions_by_platform(cfg, ep, caption, log)
    except Exception as e:
        log(f"  tags skipped: {e}")
        per_platform = {}
    if ep.get("format") != "roundup" and yt:
        per_platform = dict(per_platform or {})
        per_platform["youtube"] = yt
    _schedule(cfg, ep["id"], [video], caption, title, slots, label,
              extra={"cta": variant, "script_variant": ep.get("scriptVariant") or "control",
                     "test_format": ep.get("testFormat") or "deal"},
              comments=comments, captions=per_platform or None, hooks=_hook_plan(ep, video, hook_videos))


def _hook_plan(ep: dict, video: Path, hook_videos: list[dict] | None) -> list[dict] | None:
    """[{id, angle, file}], the main video first, when the story has rendered hook variants; else None."""
    if not hook_videos:
        return None
    return [{"id": "a", "angle": ep.get("hookAngle") or "name", "file": video}, *hook_videos]


def _schedule(cfg, ep_id: str, files: list[Path], caption: str, title: str, slots: list[str], label: str,
              only: set[str] | None = None, captions: dict[str, str] | None = None, extra: dict | None = None,
              comments: dict[str, str] | None = None, hooks: list[dict] | None = None) -> None:
    """Upload once, then one Postiz create per distinct posting time (normally one for every platform).
    `captions` overrides the caption per platform name; `comments` adds the account's first comment per platform
    name; `extra` adds ledger columns. `hooks` ([{id, angle, file}], main video first) posts each hook variant to
    its own platforms (hooks.assign), tags each caption with its "Hook:" line, and still logs one ledger row."""
    from zoneinfo import ZoneInfo
    from .postiz import Postiz, build_body, group_times, next_slot, platform_times
    posting = cfg["posting"]
    api = Postiz(posting["api_url"], posting["api_key"])
    kind = kind_of(ep_id)
    slots, tz, rotation, lists = time_plan(cfg, kind, slots)
    from .investor_map import slot_budget
    per_day, day_counts = slot_budget(posting, kind, _per_day(cfg, kind, tz), _videos_per_day(cfg, tz))
    when = next_slot(slots, tz, _taken(cfg), rotation, per_day=per_day, day_counts=day_counts,
                     min_gap_minutes=posting.get("min_gap_minutes", 0),
                     post_days=(posting.get("episode_days") or {}).get(kind) or posting.get("post_days"))
    if os.getenv("CAPMAP_POST_AT"):  # a time Santi picked for this one post (ISO with offset); overrides the slot plan
        when, lists = datetime.fromisoformat(os.environ["CAPMAP_POST_AT"]), {}
    names = [n for n, p in posting.get("platforms", {}).items() if p.get("integration_id")
             and (not only or p.get("settings", {}).get("__type", n) in only)]
    times = platform_times(when, names, lists, tz, rotation or 0, _taken_by_platform(cfg)) if lists else {n: when for n in names}
    media = [api.upload(f) for f in files]
    ids, hook_log = [], {}
    plan = _hook_groups(cfg, hooks, names, len(_live(cfg))) if hooks else [(None, set(names), media, {})]
    for v, plats, vmedia, extra_settings in plan:
        if v is not None and v["id"] != "a":
            vmedia = [api.upload(Path(v["file"]))]
        elif v is not None:
            vmedia = media
        cap, caps = caption, captions
        if v is not None:
            from .captions import with_lines
            from .hooks import line
            cap = with_lines(caption, [line(v)])
            caps = {n: with_lines(c, [line(v)]) for n, c in (captions or {}).items()}
        vids = []
        for t, group in group_times({n: t for n, t in times.items() if n in plats}):
            res = api.create(build_body(vmedia, cap, title, t, posting, only=only, names=group, captions=caps,
                                        comments=comments, settings_extra=extra_settings))
            vids += [str(r.get("postId")) for r in res] if isinstance(res, list) else [str(res)]
        ids += vids
        if v is not None:
            entry = hook_log.setdefault(v["id"], {"angle": v["angle"], "platforms": [], "post_ids": []})
            entry["platforms"] += sorted(plats)
            entry["post_ids"] += vids
            if extra_settings:
                entry["trial_reel"] = True
            log(f"  hook {v['id']} ({v['angle']}): {', '.join(sorted(plats))}")
    if hook_log:
        extra = {**(extra or {}), "hook_variants": json.dumps(hook_log, sort_keys=True)}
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


def _hook_groups(cfg, hooks: list[dict], names: list[str], rotation: int) -> list[tuple]:
    """[(variant, platform names, None, extra settings)] for one story's hook test. With hooks.instagram_trial on,
    Instagram leaves the rotation and every variant also posts there as a trial reel (shown to non-followers first;
    Instagram promotes the winner to followers by itself with SS_PERFORMANCE)."""
    from .hooks import assign, settings
    hs = settings(cfg)
    trial = hs["instagram_trial"] and "instagram" in names
    rest = [n for n in names if not (trial and n == "instagram")]
    by_id = {v["id"]: v for v in hooks}
    plan = [(by_id[i], set(ns), None, {}) for i, ns in assign(hs["groups"], rest, list(by_id), rotation).items()]
    if trial:
        reel = {"instagram": {"is_trial_reel": True, "graduation_strategy": hs["graduation"]}}
        plan += [(v, {"instagram"}, None, reel) for v in hooks]
    return plan


def main() -> None:
    ap = argparse.ArgumentParser(prog="capmap", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=None)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check-feeds", "check-funds", "portfolios", "fetch", "draft", "daily", "list", "sample", "yc"):
        sub.add_parser(name)
    sub.add_parser("investor-map", help="draft a 'Who writes the first checks' video from fetched seed and Series A deals")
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
    sub.add_parser("costs", help="Claude spend from data/costs.csv: today by workflow, last 7 days by day").add_argument("--days", type=int, default=7)
    rm = sub.add_parser("remake", help="re-render an approved or held story without posting (see post-remade)")
    rm.add_argument("id")
    pr = sub.add_parser("post-remade", help="post exactly the files a remake run made")
    pr.add_argument("id")
    pr.add_argument("--dir", default="data/videos")
    mv = sub.add_parser("move-posts", help="move scheduled stories to new times, same posts (new made before old deleted)")
    mv.add_argument("ids", nargs="+")
    mv.add_argument("--start-in", type=int, default=15, help="minutes from now for the first story")
    mv.add_argument("--at", default="", help="exact time for the first story (ISO; no zone = the ledger's zone), in place of --start-in")
    mv.add_argument("--gap", type=int, default=180, help="minutes between stories")
    mv.add_argument("--dry", action="store_true")
    mv.add_argument("--dir", default="data/videos", help="the MP4s the posts were made from (an approve run's files)")
    mv.add_argument("--keep-time", action="store_true", help="same times; with --dir set to a remake's files this "
                    "swaps in the re-rendered videos")
    sub.add_parser("probe-shots", help="read-only: what diagrams the shot planner returns per model").add_argument("ids", nargs="+")
    rd = sub.add_parser("redraft", help="rewrite one existing draft through the writer and crew, keeping its id")
    rd.add_argument("id")
    rd.add_argument("--notes", default="")
    pv = sub.add_parser("preview", help="test render of the current writer + template; uploads the MP4, never posts")
    pv.add_argument("id", nargs="?", default="")
    pv.add_argument("--yc", action="store_true")
    pv.add_argument("--yc-company", default="", help="with --yc: this company (name or YC slug) instead of a fresh pick")
    pv.add_argument("--notes", default="", help="editor notes the writer and the reviewer must follow for this story")
    pv.add_argument("--breakdown", default="", help="test the breakdown format on this video (id, URL, or 'auto')")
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
        episodes_on = bool(cfg.get("writer", {}).get("episodes") or {})
        if args.cmd == "daily" and episodes_on:
            eps = episode_day(cfg)  # Jan 2027: text pitches per episode kind; scripts only for the picks
        else:
            eps = write.draft_day(cfg, log)
        if args.cmd == "daily" and not episodes_on:
            # Without the episode plan, the Breakdown drafts on writer.breakdown.days next to whatever else that day
            # builds. With writer.episodes set, episode_day pitches it instead.
            from . import breakdown
            if breakdown.due(cfg):
                try:  # its own episode; never let it stop the deal drafts
                    if breakdown.daily(cfg, log):
                        log("breakdown drafted")
                except Exception as e:
                    skipped(f"breakdown ({e})", log)
        if args.cmd == "daily" and not episodes_on:
            from . import yc
            if yc.due(cfg):
                try:  # the weekly YC explainer is extra; never let it stop the deal drafts
                    if yc.draft(cfg, log):
                        log("YC explainer drafted")
                except Exception as e:
                    skipped(f"YC explainer ({e})", log)
            from . import formats
            if formats.origin_enabled(cfg):
                try:  # origin stories are opt-in; a failure must not stop the deal drafts
                    if formats.draft_origin(cfg, log):
                        log("origin story drafted")
                except Exception as e:
                    skipped(f"origin story ({e})", log)
            from . import roundup
            rdays = cfg.get("writer", {}).get("roundup_days", ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
            if datetime.now().strftime("%a") in rdays:
                try:  # the 24h reel is extra; never let it stop the deal drafts
                    roundup.draft(cfg, log)
                except Exception as e:
                    skipped(f"roundup ({e})", log)
            from . import investor_map
            if investor_map.due(cfg):
                try:  # the sector map is extra; never let it stop the deal drafts
                    investor_map.draft(cfg, log)
                except Exception as e:
                    skipped(f"investor map ({e})", log)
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
        if ep.get("format") != "investor-map" and not ep["source"].get("logo") and not ep["source"].get("image"):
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
        first = args.comment.strip().lower()
        remake, force = first.startswith("remake"), first.startswith("force")
        if not (remake or force):
            digest.reject_rest(cfg, ids, day)
        held = []
        for ep_id in ids:
            if remake:  # take the scheduled version down first, so the new one gets its slot
                unschedule(cfg, ep_id.split(":", 1)[1] if ep_id.startswith("roundup:") else ep_id)
            if ep_id.startswith("roundup:"):
                if not make_roundup(cfg, ep_id.split(":", 1)[1], force=force):
                    held.append(ep_id)
                continue
            _set_status(cfg, ep_id, "approved")
            if not make(cfg, ep_id, force=force):
                held.append(ep_id)
        made = [i for i in ids if i not in held]
        log(f"made: {', '.join(made) or 'nothing (skipped)'}" + (f"; held by the check: {', '.join(held)}" if held else ""))
    elif args.cmd == "remake":
        remake_story(cfg, args.id)
    elif args.cmd == "post-remade":
        post_remade(cfg, args.id, args.dir)
    elif args.cmd == "move-posts":
        move_posts(cfg, args.ids, args.start_in, args.gap, args.dry, args.dir, args.keep_time, args.at)
    elif args.cmd == "probe-shots":
        from .probe_shots import run as probe
        probe(cfg, args.ids, log)
    elif args.cmd == "redraft":
        redraft(cfg, args.id, args.notes)
    elif args.cmd == "preview":
        preview(cfg, args.id, args.yc or bool(args.yc_company), args.yc_company, args.notes, args.breakdown)
    elif args.cmd == "preview-roundup":
        preview_roundup(cfg, args.id)
    elif args.cmd == "customer":
        customer(cfg, args.action, args.brief, silent=args.silent, rewrite=args.rewrite, post=args.post)
    elif args.cmd == "costs":
        from .costs import report
        print(report(cfg["work_dir"] / "costs.csv", args.days))
    elif args.cmd == "integrations":
        from .postiz import Postiz
        for i in Postiz(cfg["posting"]["api_url"], cfg["posting"]["api_key"]).integrations():
            log(f"{i.get('providerIdentifier', i.get('identifier', '?')):<22} {i.get('id')}  {i.get('name', '')}")


def preview(cfg, ep_id: str, yc_episode: bool = False, yc_company: str = "", notes: str = "", breakdown: str = "") -> None:
    """A full test of today's writer and template on real material: rewrite (or draft), narrate, render, then upload
    the MP4 to Postiz media for a tappable link. Nothing is scheduled; run without saving the data branch.
    With no id, the newest unposted draft of that kind is used (a fresh YC candidate if none is unposted)."""
    os.environ.setdefault("CAPMAP_RUN", "test")  # test renders write on Sonnet, not Opus
    from .render import render
    from .sourceshot import attach
    from .tts import narrate
    if breakdown:
        from . import breakdown as bd
        ep = bd.draft(cfg, breakdown, log, notes=notes)
    elif yc_episode:
        from . import yc
        if not yc_company:
            picked = newest_unposted(cfg, "yc")
            if picked:
                yc_company = picked["episode"]["company"]["name"]
                log(f"preview yc: {yc_company} (newest unposted draft {picked['episode']['id']})")
            else:
                log("preview yc: no unposted YC draft; drafting a fresh candidate")
        ep = yc.draft(cfg, log, company=yc_company, notes=notes)
    else:
        if not ep_id:
            picked = newest_unposted(cfg, "deal") or newest_unposted(cfg, "deal", posted_ok=True)
            if not picked:
                raise SystemExit("preview: no deal draft at all. Pass a draft id.")
            ep_id = picked["episode"]["id"]
            log(f"preview deal: {ep_id} (newest draft)")
        d = write.load_draft(cfg, ep_id)
        item = next((i for i in fetch.load_inbox(cfg) if i["id"] == d["review"]["inbox_id"]), None)
        if not item:
            raise SystemExit(f"{ep_id}: its inbox story is gone")
        item = {**item, "company": d["episode"]["company"]["name"], "appeal": d["review"].get("appeal"),
                "lead_investor": next((i["name"] for i in d["episode"]["investors"] if i["lead"]), "")}
        ep = write.write_one(cfg, item, log, notes=notes)
    if not ep:
        raise SystemExit("preview: the writer produced no usable episode")
    rv = write.load_draft(cfg, ep["id"])["review"]
    log(f"script {ep['company']['name']}:")
    log(f"  on screen: {ep.get('hookText', '')}")
    log(f"  cover: {(ep.get('punch') or {}).get('word', '(none)')} / {(ep.get('punch') or {}).get('label', '')} / face {(ep.get('punch') or {}).get('face', '-')}")
    for s in ep["scenes"]:
        log(f"  {s['kind'].upper()}: {s['narration']}")
    log(f"  question: {ep.get('question', '')}")
    log(f"  first comment: {rv.get('first_comment', '')}")
    ep = attach(cfg, narrate(cfg, ep, log), log)
    from .broll import plan as broll
    from .drawn import attach as drawn_beat
    ep = broll(cfg, ep, log)
    ep = drawn_beat(cfg, ep, log)  # off unless drawn_beats is on: one Opus 5.6 beat in YC and breakdown videos
    _report_length(ep)
    video = render(cfg, ep, log)
    if (cfg.get("gate") or {}).get("preview", True):  # the check before posting, as a report: a preview never posts
        from .crew import gate
        res = gate.run({**cfg, "gate": {**(cfg.get("gate") or {}), "mode": "report"}}, ep, video, log)
        log(f"  check before posting: {'PASS' if not res['fails'] else 'WOULD HOLD: ' + '; '.join(res['fails'][:3])}")
    if cfg["posting"].get("api_key"):
        from .postiz import Postiz
        m = Postiz(cfg["posting"]["api_url"], cfg["posting"]["api_key"]).upload(video)
        log(f"preview {ep['company']['name']}{' (YC explainer)' if yc_episode else ' (breakdown)' if breakdown else ''}: {m.get('path')}")
    else:
        log(f"preview saved: {video}")


def redraft(cfg, ep_id: str, notes: str = "") -> None:
    """Rewrite an existing deal or YC draft with today's writer and crew (production model), under the same id, so its
    number on the day's issue still points at it. Fails loudly if the new draft would land under another id."""
    old = write.load_draft(cfg, ep_id)
    name = old["episode"]["company"]["name"]
    if kind_of(ep_id) == "yc":
        from . import yc
        ep = yc.draft(cfg, log, company=name, notes=notes)
    else:
        item = next((i for i in fetch.load_inbox(cfg) if i["id"] == old["review"]["inbox_id"]), None)
        if not item:
            raise SystemExit(f"{ep_id}: its inbox story is gone")
        item = {**item, "company": name, "appeal": old["review"].get("appeal"),
                "lead_investor": next((i["name"] for i in old["episode"]["investors"] if i["lead"]), "")}
        ep = write.write_one(cfg, item, log, notes=notes)
    if not ep:
        raise SystemExit(f"{ep_id}: the writer produced no usable episode; the old draft is unchanged")
    if ep["id"] != ep_id:
        raise SystemExit(f"{ep_id}: the rewrite landed as {ep['id']}, not under the same id")
    _set_status(cfg, ep_id, "draft")
    log(f"redrafted {ep_id}:")
    log(f"  on screen: {ep.get('hookText', '')}")
    for sc in ep["scenes"]:
        log(f"  {sc['kind'].upper()}: {sc['narration']}")
    log(f"  question: {ep.get('question', '')}")


def remake_story(cfg, ep_id: str) -> None:
    """Re-render an approved or held story as make() would, without posting: narrate (cached), b-roll, render, hook
    variants, the check as a report, and a Postiz media upload of each MP4 for a tappable link (nothing scheduled).
    The episode and file names go to data/videos/<id>.remake.json beside the MP4s, so `post-remade` can later post
    exactly the files that were looked at, not a fresh render with new b-roll picks."""
    from .render import render
    from .sourceshot import attach
    from .tts import narrate
    d = write.load_draft(cfg, ep_id)
    if d["review"]["status"] not in ("approved", "held", "posted"):
        raise SystemExit(f"{ep_id} is '{d['review']['status']}'; remake takes an approved, held or scheduled story")
    ep = dict(d["episode"])
    for k in ("music", "sfx"):  # a story that was already posted points at its old score: build this render's own
        ep.pop(k, None)
    ep = attach(cfg, narrate(cfg, ep, log), log)
    from .broll import plan as broll
    from .drawn import attach as drawn_beat
    ep = broll(cfg, ep, log)
    ep = drawn_beat(cfg, ep, log)  # off unless drawn_beats is on: one Opus 5.6 beat in YC and breakdown videos
    _report_length(ep)
    write.save_draft(cfg, ep, d["review"])
    video = render(cfg, ep, log)
    from .crew import gate
    res = gate.run({**cfg, "gate": {**(cfg.get("gate") or {}), "mode": "report"}}, ep, video, log)
    log(f"  check before posting: {'PASS' if not res['fails'] else 'WOULD HOLD: ' + '; '.join(res['fails'][:3])}")
    from . import hooks
    hook_videos = []
    if hooks.settings(cfg)["enabled"] and ep.get("hookVariants"):
        hook_videos = hooks.make_variants(cfg, ep, log, narrate=narrate, render=render) or []
    Path(video).with_name(f"{ep_id}.remake.json").write_text(json.dumps({
        "episode": ep, "video": Path(video).name, "first_comment": d["review"].get("first_comment", ""),
        "check": res["fails"], "hooks": [{**h, "file": Path(h["file"]).name} for h in hook_videos]}, indent=1))
    if cfg["posting"].get("api_key"):
        from .postiz import Postiz
        pz = Postiz(cfg["posting"]["api_url"], cfg["posting"]["api_key"])
        log(f"preview {ep['company']['name']}: {pz.upload(video).get('path')}")
        for h in hook_videos:
            log(f"preview {ep['company']['name']} hook {h['id']}: {pz.upload(h['file']).get('path')}")


def post_remade(cfg, ep_id: str, folder: str) -> None:
    """Post the files a `remake` run made (downloaded from its artifacts into folder), on the normal Postiz slots."""
    d = write.load_draft(cfg, ep_id)
    if d["review"]["status"] == "posted":
        raise SystemExit(f"{ep_id} is already posted")
    base = Path(folder)
    meta = json.loads((base / f"{ep_id}.remake.json").read_text())
    video = base / meta["video"]
    hook_videos = [{**h, "file": base / h["file"]} for h in meta.get("hooks", [])] or None
    for f in [video] + [h["file"] for h in hook_videos or []]:
        if not f.exists():
            raise SystemExit(f"{ep_id}: {f.name} is missing from the remake's files; nothing was posted")
    cmd_post(cfg, meta["episode"], video, first_comment=meta.get("first_comment", ""), hook_videos=hook_videos)
    d["review"]["status"] = "posted"
    write.save_draft(cfg, meta["episode"], d["review"])
    log(f"posted the remade {ep_id}: {meta['video']}" + (f" + {len(hook_videos)} hook variants" if hook_videos else ""))


def preview_roundup(cfg, rid: str = "") -> None:
    """Re-render a saved roundup draft (the latest by default) with today's template, b-roll and opener; upload only."""
    os.environ.setdefault("CAPMAP_RUN", "test")  # test renders write on Sonnet, not Opus
    from . import roundup
    from .broll import plan_roundup
    from .render import render
    from .tts import narrate
    if not rid:
        rid = newest_unposted_roundup(cfg) or newest_unposted_roundup(cfg, posted_ok=True)
        if not rid:
            raise SystemExit("preview-roundup: no roundup draft at all")
        log(f"preview roundup: {rid} (newest draft)")
    ep = roundup.refresh(roundup.load(cfg, rid)["episode"])
    if ep.get("lineOrder") != roundup.LINE_ORDER:  # drafted before the map, page, map order: re-word its deal lines
        ep = roundup.rewrite_lines(cfg, ep, log)
    ep["id"] = "preview-" + ep["id"]
    for k in ("music", "sfx"):  # a roundup that was already made points at its own score; build the preview's own
        ep.pop(k, None)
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


def _checked(cfg, ep: dict, video, label: str, force: bool) -> bool:
    """The check before posting (crew/gate.py). False holds the post; 'force N' on the digest posts it anyway."""
    from .crew import gate
    result = gate.run({**cfg, "gate": {**(cfg.get("gate") or {}), "mode": "report"}} if force else cfg, ep, video, log)
    if not result["ok"]:
        skipped(f"{label} held, not posted: {'; '.join(result['fails'][:3])}. The video is in the run's artifacts; "
                "reply `force <number>` on the digest to post it anyway.", log)
    return result["ok"]


def episode_day(cfg) -> list[dict]:
    """A draft day in the episode rhythm: pitches (text only) for each kind due today, per writer.episodes.
    Kinds: deal and yc pitch here; investor-map is built by code (no Claude); breakdown pitches come from its module."""
    from . import pitch
    eps_cfg = cfg["writer"]["episodes"]
    kinds = pitch.week_plan(cfg)
    log(f"episode kinds today: {', '.join(kinds) or 'none'}")
    out: list[dict] = []
    for kind in kinds:
        n = (eps_cfg.get(kind) or {}).get("candidates", 3)
        try:  # one kind failing must never stop the others
            if kind == "deal":
                out += pitch.deal_pitches(cfg, log, target=n)
            elif kind == "yc":
                out += pitch.yc_pitches(cfg, log, n=n)
            elif kind == "investor-map":
                from . import investor_map
                ep = investor_map.draft(cfg, log, scheduled=True)
                out += [ep] if ep else []
            elif kind == "breakdown":
                from . import breakdown
                out += breakdown.pitches(cfg, log, n=n) or []
            else:
                skipped(f"unknown episode kind {kind}", log)
        except Exception as e:
            skipped(f"{kind} pitches ({type(e).__name__}: {e})", log)
    return out


def make(cfg, ep_id: str, force: bool = False) -> bool:
    from .render import render
    from .sourceshot import attach
    from .tts import narrate
    d = write.load_draft(cfg, ep_id)
    if d["episode"].get("format") == "pitch":  # stage two: script the picked pitch, then make it like any draft
        from . import pitch
        new_id = pitch.script(cfg, d, log)
        if not new_id:
            skipped(f"{ep_id}: the picked pitch could not be scripted; nothing rendered", log)
            _set_status(cfg, ep_id, "held")
            return False
        _set_status(cfg, ep_id, "scripted")
        _set_status(cfg, new_id, "approved")
        return make(cfg, new_id, force=force)
    if d["episode"].get("format") == "investor-map":
        if d["review"]["status"] != "approved":
            raise SystemExit(f"{ep_id} is '{d['review']['status']}'. Approve it first: python -m capmap approve {ep_id}")
        from .investor_map import produce
        ep, video = produce(cfg, d, log)
        d["review"]["status"] = "approved"
        write.save_draft(cfg, ep, d["review"])
        cmd_post(cfg, ep, video, first_comment=d["review"].get("first_comment", ""))
        _set_status(cfg, ep_id, "posted")
        return True
    if d["episode"].get("customer"):
        raise SystemExit(f"{ep_id} is a customer video, delivered privately. To also post it publicly: "
                         f"python -m capmap customer render {d['episode']['customer']['brief']} --post")
    if d["review"]["status"] != "approved":
        raise SystemExit(f"{ep_id} is '{d['review']['status']}'. Approve it first: python -m capmap approve {ep_id}")
    bad = [s for sc in d["episode"]["scenes"] for s in re.split(r"(?<=[.!?])\s+", sc["narration"])
           if write.META.search(s)]
    if bad:
        skipped(f"{ep_id} not made: narration talks about its source or sounds machine-written: {bad[0][:160]}", log)
        raise SystemExit(f"{ep_id} not made: narration talks about its source or sounds machine-written: {bad}")
    ep = attach(cfg, narrate(cfg, d["episode"], log), log)
    from .broll import plan as broll
    from .drawn import attach as drawn_beat
    ep = broll(cfg, ep, log)
    ep = drawn_beat(cfg, ep, log)  # off unless drawn_beats is on: one Opus 5.6 beat in YC and breakdown videos
    _report_length(ep)
    write.save_draft(cfg, ep, d["review"])
    video = render(cfg, ep, log)
    if not _checked(cfg, ep, video, ep_id, force):
        _set_status(cfg, ep_id, "held")
        return False
    hook_videos = None
    from . import hooks
    if hooks.settings(cfg)["enabled"] and ep.get("hookVariants"):
        hook_videos = hooks.make_variants(cfg, ep, log, narrate=narrate, render=render) or None
    cmd_post(cfg, ep, video, first_comment=d["review"].get("first_comment", ""), hook_videos=hook_videos)
    _set_status(cfg, ep_id, "posted")
    if d["review"].get("first_comment"):
        log(f"  first comment {ep['company']['name']}: {d['review']['first_comment']}")
    return True


def validate_brief(path: str) -> None:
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
        log(f"  cover: {(ep.get('punch') or {}).get('word', '(none)')} / {(ep.get('punch') or {}).get('label', '')} / face {(ep.get('punch') or {}).get('face', '-')}")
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
    from .drawn import attach as drawn_beat
    ep = broll(cfg, ep, log)
    ep = drawn_beat(cfg, ep, log)  # off unless drawn_beats is on: one Opus 5.6 beat in YC and breakdown videos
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


def make_roundup(cfg, rid: str, force: bool = False) -> bool:
    from . import roundup
    from .render import render
    from .tts import narrate
    d = roundup.load(cfg, rid)
    bad = [s for sc in d["episode"]["scenes"] for s in re.split(r"(?<=[.!?])\s+", sc["narration"]) if write.META.search(s)]
    if bad:
        skipped(f"{rid} not made: narration talks about its source or sounds machine-written: {bad[0][:160]}", log)
        raise SystemExit(f"{rid} not made: narration talks about its source or sounds machine-written: {bad}")
    ep = narrate(cfg, roundup.refresh(d["episode"]), log)
    from .broll import plan_roundup
    ep = plan_roundup(cfg, ep, log)
    _report_length(ep)
    d["review"]["status"] = "approved"
    roundup.save(cfg, ep, d["review"])
    video = render(cfg, ep, log)
    if not _checked(cfg, ep, video, f"roundup {rid}", force):
        d["review"]["status"] = "held"
        roundup.save(cfg, ep, d["review"])
        return False
    cmd_post(cfg, ep, video)
    d["review"]["status"] = "posted"
    roundup.save(cfg, ep, d["review"])
    return True

if __name__ == "__main__":
    main()
