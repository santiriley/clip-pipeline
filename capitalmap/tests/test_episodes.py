"""Jan 2027 episode rhythm: text pitches on draft days, the script and render only for the picks."""
from datetime import date, datetime
from pathlib import Path

import yaml

from capmap import __main__ as cli
from capmap import digest, pitch, write
from capmap.postiz import next_slot

CONFIG = Path(__file__).resolve().parents[1] / "config.example.yaml"


def _cfg(tmp_path):
    cfg = yaml.safe_load(CONFIG.read_text())
    cfg["work_dir"] = tmp_path
    (tmp_path / "drafts").mkdir()
    return cfg


def _pitch(kind, slug, day):
    p = {"usable": True, "company": slug.title(), "amount": "$40M", "round": "Series B", "lead_investor": "Benchmark",
         "angle": "A clear angle", "hook": "A hook line", "key_facts": ["fact one"], "why_it_travels": "people care",
         "appeal": 8}
    return pitch._episode(kind, f"{day}-pitch-{slug}", slug.title(), "https://example.com/a", "Example", p, {})


def test_week_plan_follows_the_episode_days(tmp_path):
    cfg = _cfg(tmp_path)
    assert pitch.week_plan(cfg, datetime(2027, 1, 4)) == ["deal", "yc", "investor-map"]  # Monday
    assert pitch.week_plan(cfg, datetime(2027, 1, 7)) == ["deal", "breakdown"]  # Thursday
    assert pitch.week_plan(cfg, datetime(2027, 1, 5)) == []  # Tuesday: nothing drafted


def test_digest_shows_pitches_as_text_with_one_number_each(tmp_path):
    cfg = _cfg(tmp_path)
    day = date.today().isoformat()
    for kind, slug in [("deal", "acme"), ("yc", "zeta")]:
        write.save_draft(cfg, _pitch(kind, slug, day), {"status": "draft"})
    text, mapping = digest.build(cfg, day)
    assert mapping == {"1": f"{day}-pitch-acme", "2": f"{day}-pitch-zeta"}
    assert "text only" in text and "Pick the strongest" in text
    assert "## 1. Deal: Acme ($40M Series B)" in text
    assert "## 2. Explaining this YC startup: Zeta" in text
    assert "A clear angle" in text


def test_approving_a_pitch_scripts_it_then_makes_the_script(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    day = date.today().isoformat()
    write.save_draft(cfg, _pitch("deal", "acme", day), {"status": "approved"})
    script_id = f"{day}-acme"
    import json

    def json_only(cfg, ep, review):  # the script's markdown needs a full draft; the statuses are what matter here
        write.draft_paths(cfg, ep["id"])[0].write_text(json.dumps({"episode": ep, "review": review}))

    monkeypatch.setattr(write, "save_draft", json_only)
    json_only(cfg, {"id": script_id, "title": "Acme", "scenes": []}, {"status": "draft"})
    monkeypatch.setattr(pitch, "script", lambda cfg, d, log: script_id)
    made, original = [], cli.make

    def fake_make(cfg, ep_id, force=False):
        if ep_id == script_id:
            made.append(ep_id)
            return True
        return original(cfg, ep_id, force)

    monkeypatch.setattr(cli, "make", fake_make)
    assert cli.make(cfg, f"{day}-pitch-acme") is True
    assert made == [script_id]
    assert write.load_draft(cfg, f"{day}-pitch-acme")["review"]["status"] == "scripted"
    assert write.load_draft(cfg, script_id)["review"]["status"] == "approved"


def test_a_pitch_that_cannot_be_scripted_is_held_and_nothing_renders(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    day = date.today().isoformat()
    write.save_draft(cfg, _pitch("yc", "zeta", day), {"status": "approved"})
    monkeypatch.setattr(pitch, "script", lambda cfg, d, log: None)
    assert cli.make(cfg, f"{day}-pitch-zeta") is False
    assert write.load_draft(cfg, f"{day}-pitch-zeta")["review"]["status"] == "held"


def test_each_episode_lands_on_its_own_weekday(tmp_path):
    cfg = _cfg(tmp_path)
    days = cfg["posting"]["episode_days"]
    monday = datetime(2027, 1, 4, 13, 0, tzinfo=None)
    import zoneinfo
    monday = monday.replace(tzinfo=zoneinfo.ZoneInfo("America/New_York"))
    got = {k: next_slot(["10:30"], "America/New_York", set(), now=monday, post_days=days[k]).strftime("%a")
           for k in ["deal", "yc", "investor-map", "breakdown"]}
    assert got == {"deal": "Tue", "yc": "Wed", "investor-map": "Thu", "breakdown": "Fri"}
    thursday = monday.replace(day=7)
    assert next_slot(["10:30"], "America/New_York", set(), now=thursday, post_days=days["deal"]).strftime("%a") == "Sun"


def test_thursday_asks_the_breakdown_module_for_pitches(tmp_path, monkeypatch):
    from capmap import breakdown
    cfg = _cfg(tmp_path)
    monkeypatch.setattr(pitch, "week_plan", lambda cfg: ["breakdown"])
    asked = []
    monkeypatch.setattr(breakdown, "pitches", lambda cfg, log, n=1: asked.append(n) or [{"id": "p"}])
    assert cli.episode_day(cfg) == [{"id": "p"}]
    assert asked == [3]


def test_a_failing_episode_kind_does_not_stop_the_others(tmp_path, monkeypatch):
    cfg = _cfg(tmp_path)
    monkeypatch.setattr(pitch, "week_plan", lambda cfg: ["deal", "yc"])
    monkeypatch.setattr(pitch, "deal_pitches", lambda cfg, log, target=None: 1 / 0)
    monkeypatch.setattr(pitch, "yc_pitches", lambda cfg, log, n=3: [{"id": "yc"}])
    assert cli.episode_day(cfg) == [{"id": "yc"}]
