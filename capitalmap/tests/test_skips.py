"""Skip lines that the daily and approve workflows post on the drafts issue. No network."""
from capmap.broll import plan, plan_roundup
from capmap.notes import skipped


def test_skipped_line_is_the_issue_prefix():
    lines = []
    assert skipped("b-roll: boom", lines.append) == "skipped: b-roll: boom"
    assert lines == ["  skipped: b-roll: boom"]


def test_broll_failure_logs_skipped(monkeypatch, capsys):
    def boom(*_a, **_k):
        raise RuntimeError("commons down")

    monkeypatch.setattr("capmap.broll._plan", boom)
    ep = {"id": "2026-12-10-acme", "scenes": []}
    assert plan({}, ep) is ep
    assert "skipped: b-roll: RuntimeError: commons down" in capsys.readouterr().out


def test_roundup_broll_failure_logs_skipped(monkeypatch, capsys):
    def boom(*_a, **_k):
        raise RuntimeError("no footage")

    monkeypatch.setattr("capmap.broll._plan_roundup", boom)
    ep = {"id": "2026-12-10-roundup", "deals": [], "scenes": []}
    assert plan_roundup({}, ep) is ep
    assert "skipped: roundup b-roll: RuntimeError: no footage" in capsys.readouterr().out
