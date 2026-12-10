"""Choosing an unposted draft for a manual preview. No network."""
import json
import os
import time

from capmap import __main__ as cli


def _draft(folder, eid, status, fmt=None, company="Acme"):
    ep = {"id": eid, "company": {"name": company}}
    if fmt:
        ep["format"] = fmt
    (folder / f"{eid}.json").write_text(json.dumps({"episode": ep, "review": {"status": status}}))


def test_newest_unposted_deal_skips_posted_and_other_kinds(tmp_path):
    drafts = tmp_path / "drafts"
    drafts.mkdir()
    _draft(drafts, "2026-12-01-old", "draft")
    time.sleep(0.01)
    _draft(drafts, "2026-12-09-posted", "posted")
    time.sleep(0.01)
    _draft(drafts, "2026-12-08-yc-co", "draft", "yc", company="Icarus")
    time.sleep(0.01)
    _draft(drafts, "2026-12-10-new", "draft", company="Northwind")
    cfg = {"work_dir": tmp_path}
    deal = cli.newest_unposted(cfg, "deal")
    yc = cli.newest_unposted(cfg, "yc")
    assert deal["episode"]["id"] == "2026-12-10-new"
    assert yc["episode"]["company"]["name"] == "Icarus"
    assert cli.newest_unposted(cfg, "roundup") is None


def test_rejected_and_customer_drafts_are_not_preview_candidates(tmp_path):
    drafts = tmp_path / "drafts"
    drafts.mkdir()
    _draft(drafts, "2026-12-02-nope", "rejected")
    ep = {"id": "2026-12-03-paid", "customer": {"brief": "x"}, "company": {"name": "Paid"}}
    (drafts / "2026-12-03-paid.json").write_text(json.dumps({"episode": ep, "review": {"status": "draft"}}))
    assert cli.newest_unposted({"work_dir": tmp_path}, "deal") is None


def test_newest_unposted_roundup_skips_posted(tmp_path):
    folder = tmp_path / "roundups"
    folder.mkdir()
    old = folder / "2026-12-01-roundup.json"
    new = folder / "2026-12-11-roundup.json"
    posted = folder / "2026-12-12-roundup.json"
    old.write_text(json.dumps({"episode": {"id": "2026-12-01-roundup"}, "review": {"status": "draft"}}))
    os.utime(old, (1, 1))
    posted.write_text(json.dumps({"episode": {"id": "2026-12-12-roundup"}, "review": {"status": "posted"}}))
    os.utime(posted, (3, 3))
    new.write_text(json.dumps({"episode": {"id": "2026-12-11-roundup"}, "review": {"status": "approved"}}))
    os.utime(new, (2, 2))
    assert cli.newest_unposted_roundup({"work_dir": tmp_path}) == "2026-12-11-roundup"
