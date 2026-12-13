"""Hook test: three openings per story, one per platform group, tagged for the view log. No network, no audio."""
import csv
import json

from capmap import __main__ as cli
from capmap import hooks, stats
from capmap.postiz import build_body
from capmap.write import Draft, HookVariantOut, checked_variants

NAMES = ["tiktok", "youtube", "instagram", "x", "facebook"]
GROUPS = [["tiktok"], ["instagram"], ["youtube", "facebook", "x"]]


def ep():
    return {"id": "2099-01-01-acme", "hookText": "ACME RAISES $30M", "hookAngle": "name", "music": "bed.mp3",
            "scenes": [{"kind": "hook", "narration": "Acme just raised thirty million dollars.", "audio": "a.mp3",
                        "durationSec": 3.1, "words": [{"text": "Acme"}]},
                       {"kind": "map", "narration": "From Austin.", "audio": "episodes/2099-01-01-acme/1.mp3"}],
            "hookVariants": [{"id": "b", "angle": "cause", "narration": "First the Army signed. A week later, "
                              "thirty million dollars followed.", "hookText": "THE ARMY SIGNED FIRST"},
                             {"id": "c", "angle": "stake", "narration": "Drones are getting cheaper.",
                              "hookText": "CHEAP DRONES"}]}


def test_assign_rotates_variants_across_groups():
    seen = {g: set() for g in ("tiktok", "instagram", "youtube")}
    for r in range(3):
        a = hooks.assign(GROUPS, NAMES, ["a", "b", "c"], r)
        assert sorted(n for ns in a.values() for n in ns) == sorted(NAMES)  # every platform, once
        for vid, ns in a.items():
            for g in seen:
                if g in ns:
                    seen[g].add(vid)
    assert all(v == {"a", "b", "c"} for v in seen.values())  # every angle reaches every group in three stories


def test_assign_handles_missing_platforms_and_one_variant():
    assert hooks.assign(GROUPS, ["tiktok", "youtube"], ["a", "b", "c"], 0) == {"a": ["tiktok"], "b": ["youtube"]}
    assert hooks.assign(GROUPS, NAMES, ["a"], 5) == {"a": NAMES}
    out = hooks.assign(GROUPS, NAMES + ["threads"], ["a", "b", "c"], 0)
    assert "threads" in out["a"]  # a platform no group names posts the main hook


def test_variant_episode_swaps_only_the_hook():
    v = hooks.variants(ep())[1]
    out = hooks.variant_episode(ep(), v)
    assert out["id"] == "2099-01-01-acme-hook-b" and out["hookText"] == "THE ARMY SIGNED FIRST"
    assert out["scenes"][0]["narration"].startswith("First the Army") and "audio" not in out["scenes"][0]
    assert out["scenes"][1]["audio"] == "episodes/2099-01-01-acme/1.mp3"  # the rest keeps its voice
    assert "music" not in out and "hookVariants" not in out
    assert hooks.extra_hook_chars(ep()) == len(ep()["hookVariants"][0]["narration"]) + 27


def test_make_variants_voices_only_the_hook_scene():
    calls = []

    def narrate(cfg, e, log, only=None):
        calls.append(only)
        e["scenes"][0]["durationSec"] = 3.0
        return e

    out = hooks.make_variants({}, ep(), log=lambda *_: None, narrate=narrate, render=lambda c, e, l: f"{e['id']}.mp4")
    assert calls == [{0}, {0}]
    assert [(v["id"], v["angle"], v["file"]) for v in out] == [
        ("b", "cause", "2099-01-01-acme-hook-b.mp4"), ("c", "stake", "2099-01-01-acme-hook-c.mp4")]


def test_make_variants_skips_a_failed_variant():
    def narrate(cfg, e, log, only=None):
        if e["id"].endswith("-b"):
            raise RuntimeError("quota")
        return e
    out = hooks.make_variants({}, ep(), log=lambda *_: None, narrate=narrate, render=lambda c, e, l: "x.mp4")
    assert [v["id"] for v in out] == ["c"]


def test_hook_line_round_trips_through_captions():
    assert hooks.line({"id": "b", "angle": "cause"}) == "Hook: b · cause"
    assert hooks.hook_of("<p>Acme raised.</p><p>Hook: b · cause</p><p>#a #b</p>") == "b:cause"
    assert hooks.hook_of("no test here") == ""


def test_checked_variants_drops_repeats_and_long_ones():
    d = Draft.model_construct(hook_angle="name", hook_variants=[
        HookVariantOut(angle="name", narration="Acme raised thirty million.", hook_text="ACME"),
        HookVariantOut(angle="cause", narration=" ".join(["word"] * 30), hook_text="ACME"),
        HookVariantOut(angle="stake", narration="Acme raised thirty million.", hook_text="ACME RAISES"),
    ])
    out = checked_variants(d, ["Acme raised thirty million"], ["Acme"], log=lambda *_: None)
    assert [v.angle for v in out] == ["stake"]


def test_draft_drops_broken_variants():
    value = [{"angle": "cause", "narration": "x", "hook_text": "X"}, {"angle": "bogus"}, "nope",
             {"angle": "stake", "narration": "y", "hook_text": "Y"}, {"angle": "contrast", "narration": "z", "hook_text": "Z"}]
    assert [v.angle for v in Draft._drop_bad_hooks(value)] == ["cause", "stake"]
    assert Draft._drop_bad_hooks(None) == []


class FakePostiz:
    calls, uploads = [], []

    def __init__(self, *a):
        pass

    def upload(self, f):
        FakePostiz.uploads.append(str(f))
        return {"id": f"m{len(FakePostiz.uploads)}", "path": f"https://cdn/{f}"}

    def create(self, body):
        FakePostiz.calls.append(body)
        return [{"postId": f"p{len(FakePostiz.calls)}-{i}"} for i, _ in enumerate(body["posts"])]


def cfg_for(tmp_path, **hook_cfg):
    platforms = {n: {"integration_id": n, "settings": {"__type": n}} for n in NAMES}
    return {"work_dir": tmp_path, "hooks": {"enabled": True, "groups": GROUPS, **hook_cfg},
            "posting": {"timezone": "America/Costa_Rica", "mode": "draft", "api_url": "u", "api_key": "k",
                        "platforms": platforms}}


def run(tmp_path, **hook_cfg):
    import capmap.postiz as pz
    FakePostiz.calls, FakePostiz.uploads = [], []
    cfg = cfg_for(tmp_path, **hook_cfg)
    pz_orig = pz.Postiz
    pz.Postiz = FakePostiz
    try:
        plan = cli._hook_plan(ep(), tmp_path / "a.mp4", [{"id": "b", "angle": "cause", "file": tmp_path / "b.mp4"},
                                                         {"id": "c", "angle": "stake", "file": tmp_path / "c.mp4"}])
        cli._schedule(cfg, "2099-01-01-acme", [tmp_path / "a.mp4"], "Acme raised.\n\n#vc #ai", "t", ["19:30"], "Acme",
                      captions={"youtube": "YT text\n\n#vc"}, hooks=plan)
    finally:
        pz.Postiz = pz_orig
    return cfg


def test_schedule_posts_each_variant_once_per_platform_and_logs_one_row(tmp_path):
    cfg = run(tmp_path)
    seen = {}
    for body in FakePostiz.calls:
        for p in body["posts"]:
            name = p["integration"]["id"]
            assert name not in seen, "an account would post the same story twice"
            seen[name] = (p["value"][0]["image"][0]["path"], p["value"][0]["content"])
    assert set(seen) == set(NAMES)
    assert seen["tiktok"][0].endswith("a.mp4") and "Hook: a · name" in seen["tiktok"][1]
    assert seen["instagram"][0].endswith("b.mp4") and "Hook: b · cause" in seen["instagram"][1]
    assert seen["youtube"][0].endswith("c.mp4") and seen["youtube"][1] == "YT text\n\nHook: c · stake\n\n#vc"
    assert seen["tiktok"][1].endswith("#vc #ai")  # the tag sits above the hashtags
    rows = cli._rows(cfg)
    assert len(rows) == 1 and len(rows[0]["postiz_post_ids"].split(",")) == 5
    hv = json.loads(rows[0]["hook_variants"])
    assert hv["c"]["platforms"] == ["facebook", "x", "youtube"] and len(hv["c"]["post_ids"]) == 3
    assert stats.hooks_from_ledger(tmp_path / "ledger.csv")[hv["b"]["post_ids"][0]] == "b:cause"


def test_instagram_trial_reels_take_every_variant(tmp_path):
    run(tmp_path, instagram_trial=True)
    ig = [p for b in FakePostiz.calls for p in b["posts"] if p["integration"]["id"] == "instagram"]
    assert len(ig) == 3 and all(p["settings"]["is_trial_reel"] is True for p in ig)
    assert {p["settings"]["graduation_strategy"] for p in ig} == {"SS_PERFORMANCE"}
    others = [p for b in FakePostiz.calls for p in b["posts"] if p["integration"]["id"] != "instagram"]
    assert len(others) == 4 and not any("is_trial_reel" in p["settings"] for p in others)


def test_schedule_without_hooks_is_unchanged(tmp_path):
    import capmap.postiz as pz
    FakePostiz.calls, FakePostiz.uploads = [], []
    cfg = cfg_for(tmp_path)
    orig, pz.Postiz = pz.Postiz, FakePostiz
    try:
        cli._schedule(cfg, "2099-01-01-acme", [tmp_path / "a.mp4"], "cap", "t", ["19:30"], "Acme")
    finally:
        pz.Postiz = orig
    assert len(FakePostiz.calls) == 1 and len(FakePostiz.uploads) == 1
    assert "Hook:" not in json.dumps(FakePostiz.calls)
    assert cli._rows(cfg)[0]["hook_variants"] == ""


def test_build_body_settings_extra():
    posting = {"platforms": {"instagram": {"integration_id": "i", "settings": {"__type": "instagram",
                                                                              "post_type": "post"}}}}
    from datetime import datetime, timezone
    b = build_body({"id": "m", "path": "p"}, "c", "t", datetime(2099, 1, 1, tzinfo=timezone.utc), posting,
                   settings_extra={"instagram": {"is_trial_reel": True}})
    assert b["posts"][0]["settings"] == {"__type": "instagram", "post_type": "post", "is_trial_reel": True}


def test_snapshot_log_gains_hook_column(tmp_path):
    old = ["checked_at", "age_hours", "episode", "platform", "post_id", "published_at", "views", "likes",
           "comments", "shares", "saves", "reach", "metrics"]
    f = tmp_path / "snapshots.csv"
    with f.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=old)
        w.writeheader()
        w.writerow({c: "1" for c in old})
    stats.append_snapshots(tmp_path, [{**{c: "2" for c in old}, "hook": "b:cause"}])
    rows = list(csv.DictReader(f.open()))
    assert list(rows[0]) == stats.SNAP_COLS and rows[0]["hook"] == "" and rows[1]["hook"] == "b:cause"


def test_report_hook_table():
    posts = [{"hook": "a:name", "platform": "TT", "views": 100}, {"hook": "b:cause", "platform": "TT", "views": 300},
             {"hook": "b:cause", "platform": "TT", "views": 500}, {"platform": "TT", "views": 9}]
    lines = stats.hook_table(posts)
    assert any(l.startswith("| cause | 400 (2)") for l in lines) and any(l.startswith("| name | 100 (1)") for l in lines)
    assert stats.hook_table([{"platform": "TT", "views": 9}]) == []
