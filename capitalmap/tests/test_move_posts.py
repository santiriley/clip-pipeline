import csv
import json
from datetime import datetime, timedelta, timezone

from capmap import __main__ as m


class FakePostiz:
    def __init__(self, *a):
        pass
    posts = {}
    deleted = []
    made = []

    def list_posts(self, start, end):
        return {"posts": list(self.posts.values())}["posts"]

    def create(self, body):
        FakePostiz.made.append(body)
        out = []
        for i, p in enumerate(body["posts"]):
            nid = f"new{len(FakePostiz.made)}{i}"
            FakePostiz.posts[nid] = {"id": nid}
            out.append({"postId": nid})
        return out

    def upload(self, f):
        return {"id": "up-" + f.name, "path": "https://up/" + f.name}

    def delete(self, pid):
        FakePostiz.deleted.append(pid)
        FakePostiz.posts.pop(pid, None)


def test_move_makes_new_posts_first_then_deletes_old(tmp_path, monkeypatch):
    import capmap.postiz as pz
    monkeypatch.setattr(pz, "Postiz", FakePostiz)
    when = (datetime.now(timezone.utc) + timedelta(days=1)).astimezone().isoformat()
    FakePostiz.posts = {
        "a1": {"id": "a1", "group": "g1", "content": "cap A", "integration": {"id": "ig"},
               "image": json.dumps([{"id": "m1", "path": "https://x/v.mp4"}]),
               "settings": json.dumps({"__type": "instagram", "is_trial_reel": True})},
        "b1": {"id": "b1", "group": "g2", "content": "cap B", "integration": {"id": "tt"},
               "image": json.dumps([{"id": "m2", "path": "https://x/w.mp4"}]), "settings": json.dumps({"__type": "tiktok"})},
        "b2": {"id": "b2", "group": "g2", "content": "cap B2", "integrationId": "yt",
               "settings": {"__type": "youtube", "title": "T"}},
    }
    (tmp_path / "ep-hook-b.mp4").write_bytes(b"x")
    cfg = {"work_dir": tmp_path, "posting": {"api_url": "u", "api_key": "k", "mode": "schedule"}}
    m._ledger(cfg, {"episode": "ep", "video": "v.mp4", "scheduled_for": when, "postiz_post_ids": "a1,b1,b2",
                    "status": "schedule", "slot_local": "Mon 07:30 America/Costa_Rica",
                    "platform_times": json.dumps({"instagram": when}), "hook_variants": '{"a": {"post_ids": ["a1"]}, "b": {"post_ids": ["b1", "b2"]}}'})
    m.move_posts(cfg, ["ep"], 15, 180, files_dir=str(tmp_path))
    assert FakePostiz.made[0]["posts"][2]["value"][0]["image"] == [{"id": "up-ep-hook-b.mp4", "path": "https://up/ep-hook-b.mp4"}]
    assert len(FakePostiz.made) == 1
    assert FakePostiz.made[0]["posts"][0]["settings"]["is_trial_reel"] is True
    assert FakePostiz.made[0]["posts"][2]["integration"] == {"id": "yt"}
    assert FakePostiz.deleted == ["a1", "b1", "b2"]
    rows = list(csv.DictReader((tmp_path / "ledger.csv").open()))
    assert rows[-2]["status"] == "deleted" and rows[-1]["postiz_post_ids"] == "new10,new11,new12"
    assert "new10" in rows[-1]["hook_variants"]
    assert [r["episode"] for r in m._live(cfg)] == ["ep"]


def test_move_changes_nothing_when_a_post_is_missing(tmp_path, monkeypatch):
    import capmap.postiz as pz
    monkeypatch.setattr(pz, "Postiz", FakePostiz)
    FakePostiz.posts, FakePostiz.made, FakePostiz.deleted = {}, [], []
    when = (datetime.now(timezone.utc) + timedelta(days=1)).astimezone().isoformat()
    cfg = {"work_dir": tmp_path, "posting": {"api_url": "u", "api_key": "k", "mode": "schedule"}}
    m._ledger(cfg, {"episode": "ep", "scheduled_for": when, "postiz_post_ids": "zz", "status": "schedule"})
    try:
        m.move_posts(cfg, ["ep"], 15, 180)
    except SystemExit as e:
        assert "nothing changed" in str(e)
    assert not FakePostiz.made and not FakePostiz.deleted


def test_swap_keeps_the_time_and_uploads_the_new_files(tmp_path, monkeypatch):
    import capmap.postiz as pz
    monkeypatch.setattr(pz, "Postiz", FakePostiz)
    FakePostiz.made, FakePostiz.deleted = [], []
    when = (datetime.now(timezone.utc) + timedelta(hours=3)).replace(microsecond=0)
    FakePostiz.posts = {"a1": {"id": "a1", "group": "g1", "content": "cap A", "integration": {"id": "ig"},
                               "image": json.dumps([{"id": "m1", "path": "https://x/old.mp4"}]),
                               "settings": json.dumps({"__type": "instagram"})}}
    (tmp_path / "ep.mp4").write_bytes(b"new")
    cfg = {"work_dir": tmp_path, "posting": {"api_url": "u", "api_key": "k", "mode": "schedule"}}
    m._ledger(cfg, {"episode": "ep", "video": "v.mp4", "scheduled_for": when.astimezone().isoformat(),
                    "postiz_post_ids": "a1", "status": "schedule", "slot_local": "Sun 17:58 America/Costa_Rica",
                    "hook_variants": '{"a": {"post_ids": ["a1"]}}'})
    m.move_posts(cfg, ["ep"], 15, 180, files_dir=str(tmp_path), keep_time=True)
    assert FakePostiz.made[-1]["date"] == when.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    assert FakePostiz.made[-1]["posts"][0]["value"][0]["image"][0]["path"] == "https://up/ep.mp4"
    assert FakePostiz.deleted[-1] == "a1"
