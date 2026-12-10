"""Customer deal mode: brief validation and the brief -> episode step, with no network or API calls.

Run from capitalmap/:  pip install pytest && python -m pytest tests
"""
import json
from pathlib import Path

import pytest
import yaml

from capmap import brief as cb
from capmap import config

HERE = Path(__file__).resolve().parent.parent
EXAMPLE = HERE / "briefs" / "example.yaml"


def raw():
    return yaml.safe_load(EXAMPLE.read_text())


def write_brief(tmp_path, data, name="acme-series-a.yaml"):
    p = tmp_path / name
    p.write_text(json.dumps(data, default=str) if name.endswith(".json") else yaml.safe_dump(data))
    return p


@pytest.fixture
def cfg(tmp_path):
    c = yaml.safe_load((HERE / "config.example.yaml").read_text())
    c["work_dir"] = str(tmp_path / "data")
    c["render"]["video_dir"] = str(tmp_path / "video")
    p = tmp_path / "config.yaml"
    p.write_text(yaml.safe_dump(c))
    return config.load(str(p))


def test_example_brief_is_valid():
    b, p = cb.load(EXAMPLE)
    assert b.company.name == "Northwind Robotics"
    assert b.round.amount_usd_millions == 25
    assert b.round.display() == "$25M"
    assert cb.episode_id(p) == "customer-example"


@pytest.mark.parametrize("amount,millions,shown", [
    ("$25M", 25, "$25M"), ("$1.2B", 1200, "$1.2B"), ("$750K", 0.75, "$750K"),
    ("25 million", 25, "$25M"), ("US$3.5M", 3.5, "$3.5M"), ("$25000000", 25, "$25M"),
])
def test_amounts(amount, millions, shown):
    r = cb.Round(stage="Seed", amount=amount)
    assert r.amount_usd_millions == pytest.approx(millions)
    assert r.display() == shown


def test_non_usd_needs_usd_figure():
    with pytest.raises(ValueError):
        cb.Round(stage="Seed", amount="€5M")
    r = cb.Round(stage="Seed", amount="€5M", amount_usd_millions=5.4)
    assert r.display() == "€5M"


@pytest.mark.parametrize("bad", ["lots", "$25", "25X"])
def test_bad_amounts(bad):
    with pytest.raises(ValueError):
        cb.Round(stage="Seed", amount=bad)


@pytest.mark.parametrize("mutate,needle", [
    (lambda d: d.pop("investors"), "investors"),
    (lambda d: d.update(investors=[{"name": f"Fund {i}"} for i in range(6)]), "at most 5"),
    (lambda d: d.update(investors=[{"name": "A"}, {"name": "a"}]), "duplicate"),
    (lambda d: d.update(key_facts=[]), "key_facts"),
    (lambda d: d["company"]["hq"].pop("city"), "company.hq.city"),
    (lambda d: d["company"].update(logo="missing.png"), "company.logo"),
    (lambda d: d["company"].update(website="not a site"), "website"),
    (lambda d: d.update(date="next week"), "date"),
    (lambda d: d.update(announcement_url="techcrunch.com/x"), "announcement_url"),
    (lambda d: d.update(surprise=1), "surprise"),
])
def test_invalid_briefs(tmp_path, mutate, needle):
    d = raw()
    mutate(d)
    with pytest.raises(SystemExit) as e:
        cb.load(write_brief(tmp_path, d))
    assert needle in str(e.value)


def test_json_brief_and_local_logo(tmp_path):
    (tmp_path / "logos").mkdir()
    (tmp_path / "logos" / "acme.png").write_bytes(b"\x89PNG" + b"0" * 500)
    d = raw()
    d["company"]["logo"] = "logos/acme.png"
    b, p = cb.load(write_brief(tmp_path, d, "acme.json"))
    assert b.company.logo == "logos/acme.png"
    assert cb.episode_id(p) == "customer-acme"


def test_warnings():
    d = raw()
    for i in d["investors"]:
        i["lead"] = False
    d["company"]["website"] = ""
    b = cb.Brief.model_validate(d)
    w = " ".join(b.warnings())
    assert "treated as the lead" in w and "no website" in w


def fake_draft(**over):
    """What the writer might return, including facts that differ from the brief (the brief must win)."""
    from capmap.write import CityRef, Draft, InvestorOut, SceneOut
    base = dict(
        usable=True, skip_reason="", company_name="Northwind", company_what="Truck-unloading robots",
        company_city=CityRef(name="Dallas", country="US"), company_site="", round="Series B",
        amount_usd_millions=30, amount_display="$30M", amount_evidence="x", valuation_display="$1B",
        investors=[InvestorOut(name="Sequoia Capital", lead=True, city=CityRef(name="Menlo Park", country="US"), city_from_knowledge=True),
                   InvestorOut(name="Lux Capital", lead=False, city=CityRef(name="New York", country="US"), city_from_knowledge=True)],
        kicker="SERIES A · ROBOTICS", headline="Robots unload trucks in 40 min", hook_text="SEQUOIA BETS ON TRUCK ROBOTS", cover_word="ROBOTS.",
        chart_title="", chart_points=[], chart_footnote="", take="Warehouses are the next robot market.",
        question="Would you trust a robot with your groceries?", first_comment="Our take: yes.",
        scenes=[SceneOut(kind=k, narration=f"{k} line.") for k in ("hook", "map", "deal", "take")],
        facts_to_check=[],
    )
    base.update(over)
    return Draft(**base)


def test_brief_pins_the_facts_and_saves_a_customer_draft(cfg):
    b, p = cb.load(EXAMPLE)
    ep = cb.build_episode(cfg, b, p, cb.apply_brief(fake_draft(), b), log=lambda m: None)
    assert ep["id"] == "customer-example"
    assert ep["format"] == "deal" and ep["customer"]["brief"] == "example.yaml"
    assert ep["company"]["name"] == "Northwind Robotics"
    assert ep["company"]["city"]["name"] == "Austin"
    assert ep["company"]["site"] == "northwindrobotics.example"
    assert ep["deal"] == {"amount": "$25M", "amountValue": 25, "round": "Series A"}  # no invented valuation
    assert ep["date"] == "Dec 8, 2026"
    names = [i["name"] for i in ep["investors"]]
    assert names == ["Sequoia Capital", "Y Combinator", "Lux Capital"]
    assert [i["lead"] for i in ep["investors"]] == [True, False, False]
    assert ep["investors"][1]["city"]["name"] == "San Francisco"  # from the brief
    assert ep["investors"][2]["city"]["name"] == "New York"  # from the writer, flagged
    assert ep["source"]["url"] == "https://northwindrobotics.example"
    saved = json.loads((cfg["work_dir"] / "drafts" / "customer-example.json").read_text())
    assert saved["review"]["customer"] is True
    assert any("Lux Capital HQ" in f for f in saved["review"]["facts_to_check"])


def test_customer_drafts_stay_out_of_the_daily_issue_and_covered_list(cfg):
    from capmap import digest, write
    b, p = cb.load(EXAMPLE)
    ep = cb.build_episode(cfg, b, p, cb.apply_brief(fake_draft(), b), log=lambda m: None)
    d = write.load_draft(cfg, ep["id"])
    d["review"]["status"] = "rendered"
    write.save_draft(cfg, d["episode"], d["review"])
    _, mapping = digest.build(cfg)
    assert mapping == {}
    assert "northwind robotics" not in write.covered(cfg)


def test_make_refuses_customer_videos(cfg):
    from capmap.__main__ import make
    from capmap import write
    b, p = cb.load(EXAMPLE)
    ep = cb.build_episode(cfg, b, p, cb.apply_brief(fake_draft(), b), log=lambda m: None)
    d = write.load_draft(cfg, ep["id"])
    d["review"]["status"] = "approved"
    write.save_draft(cfg, d["episode"], d["review"])
    with pytest.raises(SystemExit) as e:
        make(cfg, ep["id"])
    assert "customer video" in str(e.value)


def test_no_lead_means_first_investor_leads(cfg):
    d = raw()
    for i in d["investors"]:
        i["lead"] = False
    b = cb.Brief.model_validate(d)
    out = cb.apply_brief(fake_draft(), b)
    assert [i.lead for i in out.investors] == [True, False, False]


def test_hq_coordinates_override(cfg, tmp_path):
    d = raw()
    d["company"]["hq"].update(lat=30.0, lon=-97.0)
    b, p = cb.load(write_brief(tmp_path, d))
    ep = cb.build_episode(cfg, b, p, cb.apply_brief(fake_draft(), b), log=lambda m: None)
    assert (ep["company"]["city"]["lat"], ep["company"]["city"]["lon"]) == (30.0, -97.0)


def test_local_logo_is_copied_into_the_episode(cfg, tmp_path):
    (tmp_path / "acme.png").write_bytes(b"\x89PNG" + b"0" * 500)
    d = raw()
    d["company"]["logo"] = "acme.png"
    b, p = cb.load(write_brief(tmp_path, d))
    ep = cb.attach_logo(cfg, {"id": "customer-acme-series-a", "company": {}}, b, p, log=lambda m: None)
    assert ep["company"]["logo"] == "episodes/customer-acme-series-a/customer-logo.png"
    assert (Path(cfg["render"]["video_dir"]) / "public" / ep["company"]["logo"]).exists()


def test_post_caption_discloses_paid_partnership(cfg):
    ep = {"company": {"name": "Northwind Robotics"}, "headline": "Robots unload trucks", "question": "Would you?"}
    assert "Paid partnership with Northwind Robotics. Robots unload trucks." in cb.customer_caption(cfg, ep)
