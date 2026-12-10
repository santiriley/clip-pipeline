"""Caption tagging: only handles from the checked table, the company's own site or the source text. No network."""
from capmap import tags

TABLE = tags.load_table()


def cfg_for(tmp_path, **tags_cfg):
    platforms = {n: {"integration_id": n[0], "settings": {"__type": t}} for n, t in
                 (("x", "x"), ("instagram", "instagram"), ("tiktok", "tiktok"), ("youtube", "youtube"), ("facebook", "facebook"))}
    return {"work_dir": tmp_path, "posting": {"platforms": platforms, "tags": {"enabled": True, **tags_cfg}}}


PANGRAM = {"id": "2026-12-08-pangram", "company": {"name": "Pangram Labs", "site": "pangram.com"},
           "investors": [{"name": "Andreessen Horowitz (a16z)", "lead": True}, {"name": "Menlo Ventures", "lead": False}]}


def test_table_matches_names_aliases_and_parentheticals():
    assert tags.lookup(TABLE, "Andreessen Horowitz (a16z)", "x") == "@a16z"
    assert tags.lookup(TABLE, "a16z", "x") == "@a16z"
    assert tags.lookup(TABLE, "Sequoia Capital", "x") == "@sequoia"
    assert tags.lookup(TABLE, "Lightspeed Venture Partners", "x") == "@lightspeedvp"


def test_unknown_names_and_unchecked_platforms_stay_untagged():
    assert tags.lookup(TABLE, "Some Angel Syndicate", "x") == ""
    assert tags.lookup(TABLE, "Andreessen Horowitz", "instagram") == ""  # nobody checked IG yet
    assert tags.lookup(TABLE, "Altimeter Capital", "x") == ""  # @altcap is Brad Gerstner, not the firm


def test_every_table_handle_is_well_formed_and_sourced():
    for e in {id(e): e for e in TABLE.values()}.values():
        assert e.get("source") and e.get("checked")
        for k in ("x", "instagram", "tiktok", "youtube", "facebook"):
            if e.get(k):
                assert tags.HANDLE.match(e[k]), e


def test_site_links_one_account_per_platform():
    hrefs = ["https://twitter.com/PangramLabs", "https://x.com/intent/tweet?text=hi", "https://www.linkedin.com/company/x",
             "https://www.instagram.com/pangram/", "https://www.instagram.com/p/abc123/",
             "https://www.tiktok.com/@pangram.labs", "https://x.com/PangramLabs/status/1", "https://facebook.com/sharer.php"]
    assert tags.links_to_handles(hrefs) == {"x": "@PangramLabs", "instagram": "@pangram", "tiktok": "@pangram.labs"}
    # two different X accounts linked (e.g. company + founder): ambiguous, so none
    assert "x" not in tags.links_to_handles(["https://x.com/acme", "https://x.com/acme_ceo"])


def test_captions_per_platform(tmp_path):
    html = '<a href="https://x.com/PangramLabs">X</a><a href="https://instagram.com/pangramlabs">IG</a>'
    cfg = cfg_for(tmp_path)
    cap = "a16z bets $50M on spotting AI. Source: TechCrunch.\n\nYes or no?\n\n#venturecapital #startups"
    out = tags.captions_by_platform(cfg, PANGRAM, cap, log=lambda *_: None, get=lambda url: html)
    assert set(out) == {"x", "instagram"}  # tiktok/youtube: nothing known; facebook: not tagged
    assert out["x"].startswith("a16z bets $50M on spotting AI. Source: TechCrunch.\n\n@PangramLabs · led by @a16z\n\n")
    assert out["instagram"].endswith("@pangramlabs\n\n#venturecapital #startups")
    # the site was read once and cached
    assert (tmp_path / "handles-site.json").exists()
    again = tags.captions_by_platform(cfg, PANGRAM, cap, log=lambda *_: None, get=lambda url: 1 / 0)
    assert again == out


def test_writer_handles_from_source_are_used(tmp_path):
    ep = {"company": {"name": "Acme", "handles": {"x": "@acme_ai"}}, "investors": []}
    assert tags.handles_for(cfg_for(tmp_path, from_company_site=False), ep, "x", TABLE) == ("@acme_ai", [])


def test_roundup_tags_known_leads_only(tmp_path):
    ep = {"format": "roundup", "deals": [{"company": "Amca", "lead": "Andreessen Horowitz"},
                                         {"company": "Rivan", "lead": "Ribbit Capital"}, {"company": "Z", "lead": ""}]}
    assert tags.handles_for(cfg_for(tmp_path), ep, "x", TABLE) == ("", ["@a16z", "@RibbitCapital"])
    assert tags.tag_line("", ["@a16z", "@RibbitCapital"]) == "Led by @a16z @RibbitCapital"


def test_disabled(tmp_path):
    cfg = cfg_for(tmp_path)
    cfg["posting"]["tags"]["enabled"] = False
    assert tags.captions_by_platform(cfg, PANGRAM, "cap", get=lambda u: "") == {}
