"""Money Map: curated topics, fact-only scripts, cadence, the daily cap, and the format tag.

No network. Run from capitalmap/: python3 -m pytest
"""
import json
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import yaml

from capmap import __main__ as cli
from capmap import config, digest
from capmap.growth import format_of_content, kind_of_content
from capmap.investor_map import slot_budget
from capmap.money_map import (
    FORMAT, attach_scene_audio, build_episode, caption_for, check_script, draft, due, episode_seconds,
    lines_too_alike, load_catalog, load_topics, looks_historic, next_topic, repeated_pair, rotation,
    settings, tts_requests, used_ids, visual_changes_before,
)
from capmap.postiz import next_slot

HERE_CFG = config.HERE / "config.example.yaml"
CR = ZoneInfo("America/Costa_Rica")
START = date(2026, 12, 14)


def cfg_for(tmp_path):
    raw = yaml.safe_load(HERE_CFG.read_text())
    raw["work_dir"] = str(tmp_path / "data")
    path = tmp_path / "config.yaml"
    path.write_text(yaml.safe_dump(raw))
    return config.load(str(path))


def test_catalog_is_thirty_sourced_topics():
    topics = load_catalog()
    assert len(topics) == 30
    assert len({t.id for t in topics}) == 30
    sports = [t for t in topics if t.category == "sports"]
    assert len(sports) == 9
    assert {t.category for t in topics} <= {"history", "modern", "sports"}
    for t in topics:
        assert t.title.startswith(("How", "Why")) and t.title.endswith("?")
        assert t.hook.startswith(("How", "Why"))
        assert len(t.places) >= 2
        for p in t.places:
            assert -90 <= p.lat <= 90 and -180 <= p.lon <= 180
        assert t.facts
        for f in t.facts:
            assert f.source_url.startswith("https://")


def test_fallback_scripts_do_not_pad_and_do_not_repeat_lines():
    pins = [
        "The pins run from Washington to Sitka, then on to St. Petersburg.",
        "The pins run from Sitka to St. Petersburg, then on to Washington.",
        "The pins run from St. Petersburg to Washington, then on to Sitka.",
    ]
    assert repeated_pair(pins, ["Washington", "Sitka", "St. Petersburg"])
    assert lines_too_alike("Start in Washington.", "Start in Sitka.", ["Washington", "Sitka"])
    for topic in load_catalog():
        ep, review = build_episode(topic, START)
        lines = [s["narration"] for s in ep["scenes"]]
        assert repeated_pair(lines, [p.name for p in topic.places]) is None, topic.id
        assert not any("pins run" in line.lower() for line in lines)
        assert not any(line.startswith("Start in ") or line.startswith("Then look at ") for line in lines)
        # No filler. A thin fact list stays short instead of inventing extra scenes.
        if not topic.script:
            assert len(ep["scenes"]) == 3 + len(topic.facts)
            assert episode_seconds(ep["scenes"]) <= 90
        assert ep["format"] == FORMAT
        assert ep["test_format"] == "money_map"
        assert review["test_format"] == "money_map"
        assert ep["id"] == f"2026-12-14-money-map-{topic.id}"
        check_script(ep, topic)


def test_alaska_sample_is_a_full_puzzle_without_filler():
    topic = next(t for t in load_catalog() if t.id == "alaska")
    ep, _ = build_episode(topic, START)
    lines = [s["narration"] for s in ep["scenes"]]
    words = sum(len(line.split()) for line in lines)
    assert 190 <= words <= 230, words
    assert 75 <= episode_seconds(ep["scenes"]) <= 90
    assert visual_changes_before(ep["scenes"], 10) >= 3
    assert lines[0].startswith("How ")
    assert "7.2 million" in lines[-1] and "Alaska" in lines[-1]
    total = words
    before = 0
    rehook_at = None
    for line in lines:
        if line.lower().startswith("so how"):
            rehook_at = before / total
            break
        before += len(line.split())
    assert rehook_at is not None and 0.65 <= rehook_at <= 0.85, rehook_at
    # Every scene is pinned, and the saved TTS file is this script.
    assert all(s.get("place") for s in ep["scenes"])
    saved = json.loads((config.HERE / "samples" / "money-map" / "alaska-tts.json").read_text())
    assert saved["character_count"] == sum(len(s["request"]["text"]) for s in saved["scenes"])
    assert [s["request"]["text"] for s in saved["scenes"]] == lines
    assert saved["voice_id"] == "IKne3meq5aSn9XLyUdCD"
    assert saved["voice_settings"]["speed"] == 1.12


def test_a_line_that_is_not_in_the_topic_file_is_refused():
    topic = load_catalog()[0]
    ep, _ = build_episode(topic, START)
    ep["scenes"][-1]["narration"] = "The secret price was 99 billion dollars."
    try:
        check_script(ep, topic)
    except ValueError as e:
        assert "not in the topic file" in str(e)
    else:
        raise AssertionError("extra sentence was accepted")


def test_rotation_spaces_sports_at_two_or_three_a_week_without_repeats():
    order = rotation(load_catalog())
    assert len(order) == 30
    assert len({t.id for t in order}) == 30
    for week in range(4):
        chunk = order[week * 7:(week + 1) * 7]
        sports = sum(t.category == "sports" for t in chunk)
        assert 2 <= sports <= 3, (week, sports, [t.id for t in chunk])
    cats = [t.category for t in order]
    assert not any(a == "sports" and b == "sports" for a, b in zip(cats, cats[1:]))


def test_drafts_walk_the_rotation_once_and_then_stop(tmp_path):
    cfg = cfg_for(tmp_path)
    assert not due(cfg, START - timedelta(days=1))
    assert draft(cfg, log=lambda *_a, **_k: None, today=START - timedelta(days=1)) is None
    assert due(cfg, START)
    seen = []
    day = START
    for _ in range(30):
        ep = draft(cfg, log=lambda *_a, **_k: None, today=day)
        assert ep is not None
        again = draft(cfg, log=lambda *_a, **_k: None, today=day)
        assert again["id"] == ep["id"]
        seen.append(ep["topic_id"])
        day += timedelta(days=1)
    assert seen == [t.id for t in rotation(load_catalog())]
    assert len(used_ids(cfg)) == 30
    assert next_topic(load_catalog(), used_ids(cfg)) is None
    assert draft(cfg, log=lambda *_a, **_k: None, today=day) is None


def test_disabled_and_before_start_do_not_draft(tmp_path):
    cfg = cfg_for(tmp_path)
    cfg["money_map"]["enabled"] = False
    assert not due(cfg, START)
    cfg["money_map"]["enabled"] = True
    cfg["money_map"]["start"] = "2026-12-20"
    assert not due(cfg, START)
    assert due(cfg, date(2026, 12, 20))


def test_format_tag_on_caption_stats_ledger_and_digest(tmp_path):
    topic = next(t for t in load_catalog() if t.id == "alaska")
    ep, _ = build_episode(topic, START)
    cap = caption_for(ep)
    assert cap.lower().startswith("money map:")
    assert format_of_content(cap) == "money_map"
    assert kind_of_content(cap) == "money_map"
    assert format_of_content("Who writes the first checks in AI.") == "investor-map"
    assert format_of_content("Baseten raised $3B. Source: TechCrunch.") == ""
    assert cli.kind_of(ep["id"]) == "money_map"
    cfg = cfg_for(tmp_path)
    saved = draft(cfg, log=lambda *_a, **_k: None, today=START)
    body, mapping = digest.build(cfg, START.isoformat())
    assert "test_format=money_map" in body
    assert saved["id"] in mapping.values()
    cli._ledger(cfg, {"episode": saved["id"], "video": "v.mp4", "scheduled_for": "2026-12-14T05:00:00+00:00",
                      "postiz_post_ids": "p1", "status": "draft"})
    row = cli._rows(cfg)[-1]
    assert row["kind"] == "money_map"
    assert row["format"] == "money_map"


def test_midday_slot_does_not_collide_and_the_cap_stays_at_four():
    raw = yaml.safe_load(HERE_CFG.read_text())
    assert raw["posting"]["max_videos_per_day"] == 4
    assert raw["posting"]["max_videos_per_day_investor_map_days"] == 5
    assert raw["posting"]["deals_per_day"] == 1
    assert raw["money_map"]["enabled"] is True
    assert str(raw["money_map"]["start"]) == "2026-12-14"
    assert raw["money_map"]["per_day"] == 1
    assert raw["money_map"]["slots_cr"] == ["12:00"]
    assert raw["money_map"]["slots_et"] == ["13:00"]  # 13:00 Eastern is 12:00 Costa Rica
    others = []
    for key in ("deal", "yc", "roundup", "investor-map"):
        others += raw["posting"]["time_test"][key]
    assert "12:00" not in others
    assert "11:30" in raw["posting"]["time_test"]["deal"]
    assert "12:30" in raw["posting"]["time_test"]["yc"]
    # Investor map still only Tue/Thu/Sat. 14 Dec 2026 is a Monday, so it is not due that day.
    from capmap.investor_map import due as investor_due
    assert date(2026, 12, 14).strftime("%a") == "Mon"
    assert not investor_due({"writer": {}}, START)
    assert investor_due({"writer": {}}, date(2026, 12, 15))  # Tuesday

    day = START
    now = datetime(2026, 12, 14, 8, 0, tzinfo=CR)
    posting = {"max_videos_per_day": 4, "money_map_per_day": 1, "deals_per_day": 1}
    per, counts = slot_budget(posting, "money_map", {}, {day: 4})
    assert next_slot(["12:00"], "America/Costa_Rica", set(), per_day=per, day_counts=counts, now=now).date() > day
    per, counts = slot_budget(posting, "money_map", {day: 1}, {day: 1})
    assert next_slot(["12:00"], "America/Costa_Rica", set(), per_day=per, day_counts=counts, now=now).date() > day
    per, counts = slot_budget(posting, "money_map", {}, {day: 3})
    assert next_slot(["12:00"], "America/Costa_Rica", set(), per_day=per, day_counts=counts, now=now).date() == day
    # A third deal still cannot land on a day that already has its one deal, even under the cap of 4.
    per, counts = slot_budget(posting, "deal", {day: 1}, {day: 1})
    assert next_slot(["07:30", "11:30"], "America/Costa_Rica", set(), per_day=per, day_counts=counts, now=now).date() > day


def test_historic_brief_in_briefs_validates_and_can_be_drafted(tmp_path):
    sample = config.HERE / "briefs" / "example-historic.yaml"
    assert looks_historic(sample)
    assert not looks_historic(config.HERE / "briefs" / "example.yaml")
    topics = load_topics(sample)
    assert len(topics) == 1 and topics[0].id == "alaska-sample"
    ep, _ = build_episode(topics[0], START)
    assert episode_seconds(ep["scenes"]) <= 90
    assert not any("pins run" in s["narration"].lower() for s in ep["scenes"])
    cfg = cfg_for(tmp_path)
    saved = draft(cfg, log=lambda *_a, **_k: None, today=START, topic=topics[0])
    assert saved["topic_id"] == "alaska-sample"
    # The catalog's Alaska topic is still unused.
    assert "alaska" not in used_ids(cfg)
    assert "alaska-sample" in used_ids(cfg)
    text = json.dumps(json.loads((cfg["work_dir"] / "drafts" / f"{saved['id']}.json").read_text()))
    assert "99 billion" not in text
    assert "pins run" not in text


def test_attach_scene_audio_uses_the_alignment_and_no_network(tmp_path):
    payload = {"alignment": {
        "characters": list("Hi there"),
        "character_start_times_seconds": [0.10, 0.20, 0.30, 0.50, 0.60, 0.70, 0.80, 0.90],
        "character_end_times_seconds": [0.20, 0.30, 0.40, 0.60, 0.70, 0.80, 0.90, 1.00],
    }}
    scene = {"kind": "hook", "narration": "Hi there"}
    attach_scene_audio(scene, payload, "episodes/sample/0.mp3")
    assert scene["audio"] == "episodes/sample/0.mp3"
    assert [w["text"] for w in scene["words"]] == ["Hi", "there"]
    assert scene["audioOffsetSec"] == 0.02
    assert scene["durationSec"] == 1.13
