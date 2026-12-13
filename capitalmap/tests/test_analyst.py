import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from capmap.crew import analyst

NOW = datetime(2026, 12, 14, 12, tzinfo=timezone.utc)


def _setup(tmp_path):
    stats, data = tmp_path / "stats", tmp_path / "data"
    (data / "drafts").mkdir(parents=True)
    stats.mkdir()
    posts, ledger = {}, ["logged_at,episode,postiz_post_ids,status"]
    for i, (slug, views) in enumerate([("arondite", 1900), ("pangram", 300), ("viktor", 250), ("baseten", 90)]):
        ep = f"2026-12-0{i + 5}-{slug}"
        ids = [f"{slug}-tt", f"{slug}-yt"]
        ledger.append(f"x,{ep},\"{','.join(ids)}\",schedule")
        for pid, plat, v in [(ids[0], "TT", views), (ids[1], "YT", views // 3)]:
            posts[pid] = {"platform": plat, "views": v, "kind": "deal", "state": "PUBLISHED", "title": slug,
                          "publishDate": (NOW - timedelta(days=5 + i)).isoformat()}
        (data / "drafts" / f"{ep}.json").write_text(json.dumps({"episode": {
            "headline": f"{slug} headline", "kicker": "SERIES A", "take": "t",
            "scenes": [{"kind": "hook", "narration": f"First the {slug} hook.  Then more."}]}}))
    posts["old"] = {"platform": "TT", "views": 5, "kind": "deal", "publishDate": (NOW - timedelta(days=60)).isoformat()}
    posts["gone"] = {"platform": "TT", "views": 5, "deleted": True, "publishDate": NOW.isoformat()}
    (stats / "posts.json").write_text(json.dumps(posts))
    (data / "ledger.csv").write_text("\n".join(ledger) + "\n")
    return stats, data


def test_rows_merge_platform_copies_and_read_the_script(tmp_path):
    stats, data = _setup(tmp_path)
    vids = analyst.rows(json.loads((stats / "posts.json").read_text()),
                        analyst.episodes_by_post(data / "ledger.csv"), data, NOW)
    assert [v["id"] for v in vids][0] == "2026-12-05-arondite" and len(vids) == 4
    a = vids[0]
    assert a["views"] == {"TT": 1900, "YT": 633} and a["headline"] == "arondite headline"
    assert a["hook"] == "First the arondite hook. Then more." and a["age_h"] == 5 * 24
    assert "views: TT 1900, YT 633" in analyst.table(vids)


class _Msgs:
    def __init__(self, out):
        self.out, self.seen = out, {}

    def parse(self, **kw):
        self.seen.update(kw)
        return SimpleNamespace(stop_reason="end_turn", parsed_output=self.out)


def test_run_writes_lessons_and_the_writer_reads_only_its_notes(tmp_path):
    stats, data = _setup(tmp_path)
    out = analyst.Lessons(summary="Cause-and-effect hooks won.", try_next=["test a question hook"],
                          findings=[analyst.Finding(finding="Arondite beat the rest", videos=["2026-12-05-arondite"],
                                                    confidence="hunch")],
                          writer_notes=["Open on cause and effect", "Name the buyer in sentence one"])
    msgs = _Msgs(out)
    path = analyst.run(stats, data, NOW, msgs)
    assert msgs.seen["model"] == "claude-sonnet-5-5" and msgs.seen["output_config"] == {"effort": "high"}
    assert path.read_text() == (data / "lessons" / "2026-12-14.md").read_text()
    notes = analyst.writer_notes(data)
    assert "- Open on cause and effect" in notes and "Arondite beat" not in notes


def test_too_few_videos_or_a_failure_writes_nothing(tmp_path):
    stats, data = _setup(tmp_path)
    assert analyst.analyse(_Msgs(None), []) is None

    class Boom:
        def parse(self, **kw):
            raise RuntimeError("x")

    assert analyst.run(stats, data, NOW, Boom()) is None
    assert not (data / "lessons").exists() and analyst.writer_notes(data) == ""


def test_empty_notes_add_nothing_to_the_prompt(tmp_path):
    (tmp_path / "lessons").mkdir()
    (tmp_path / "lessons" / "latest.md").write_text("# x\n\n## Writer notes\nThese go in.\n- none yet\n")
    assert analyst.writer_notes(tmp_path) == ""
