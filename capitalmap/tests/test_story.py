"""Story shape, picker weights, hashtags, endings, and format tags. No network and no model calls."""
from pathlib import Path

import yaml

from capmap import captions, formats, growth, story
from capmap.fetch import is_funding, keywords_for
from capmap.tts import voice_speed
from capmap.write import PICK_RULES, STYLE


class P:
    def __init__(self, id, appeal, company="", reason="", lead=""):
        self.id = id
        self.appeal = appeal
        self.company = company
        self.reason = reason
        self.lead_investor = lead


def test_prompt_keeps_the_hook_clock_and_refuses_an_investment_verdict():
    assert "spoken by the end of the second sentence" in STYLE
    assert "source states both halves" in STYLE
    assert "IT PAID OFF" not in STYLE
    assert "$30B VALUATION. MONTHS AFTER ITS LAST ROUND." in STYLE
    assert "Nvidia didn't back" not in STYLE
    assert "good or bad investment" in STYLE
    assert "Do not skip acquisitions" in PICK_RULES
    assert "Skip fund closes, acquisitions" not in PICK_RULES


def test_surprise_weight_prefers_famous_stakes_and_downranks_unknown_infra():
    famous = P("1", 6, company="White Circle", reason="OpenAI insiders led a mega round")
    infra = P("2", 8, company="PipeCo", reason="B2B infrastructure platform for developer tools")
    ranked = story.apply_surprise([infra, famous], {
        "1": {"title": "OpenAI backs White Circle", "summary": "a $2B round"},
        "2": {"title": "PipeCo raises for its B2B infrastructure", "summary": "developer tools"},
    })
    assert [p.id for p in ranked] == ["1", "2"]
    assert ranked[0].appeal > ranked[1].appeal


def test_mega_ma_and_valuation_fight_and_young_founder_move_the_score():
    assert story.surprise_bonus("Tesla acquired Solar for $2 billion") >= 3
    assert story.surprise_bonus("the two sides walked away over the valuation") >= 2
    assert story.surprise_bonus("a 19 year-old founder, backed by a16z") >= 5
    assert story.surprise_bonus("unknown B2B infrastructure developer tool") < 0
    assert story.famous_stake("Amazon snaps up a startup for $2 billion")
    assert not story.famous_stake("a small studio was acquired for $4M")
    assert "meta" not in story.famous_ids("metadata platform")


def test_variant_alternates_and_control_is_the_default():
    assert story.script_variant({}, 0) == "control"
    assert story.script_variant({}, 1) == "control"
    cfg = {"writer": {"script": {"mode": "ab"}}}
    assert story.script_variant(cfg, 0) == "control"
    assert story.script_variant(cfg, 1) == "story-shape"
    assert story.script_variant(cfg, 2) == "control"
    shaped = story.with_variant(STYLE, cfg, "story-shape")
    assert "170" in shaped and "65" in shaped and shaped.startswith(STYLE[:40])
    assert story.with_variant(STYLE, cfg, "control") == STYLE


def test_voice_speed_is_per_variant():
    cfg = {"voice": {"speed": 1.12}, "writer": {"script": {"story_shape": {"voice_speed": 1.05}}}}
    assert voice_speed(cfg, {"scriptVariant": "control"}) == 1.12
    assert voice_speed(cfg, {"scriptVariant": "story-shape"}) == 1.05
    assert voice_speed({"voice": {"speed": 1.12}}, None) == 1.12


def test_hashtags_are_company_investor_sector_and_venturecapital():
    ep = {"company": {"name": "Pangram Labs", "what": "spots AI text"},
          "kicker": "SERIES A · AI SAFETY",
          "investors": [{"name": "Andreessen Horowitz (a16z)", "lead": True}, {"name": "Quiet Capital", "lead": False}]}
    tags = story.hashtags_for(ep, {"hashtags": ["#venturecapital", "#startups"]})
    assert tags[0] == "#PangramLabs"
    assert "#AndreessenHorowitz" in tags
    assert "#AiSafety" in tags or "#AISafety" in tags
    assert "#venturecapital" in tags
    assert "#QuietCapital" not in tags
    assert 3 <= len(tags) <= 6
    thin = story.hashtags_for({"company": {}, "investors": []}, {"hashtags": ["#startups", "#funding"]})
    assert "#venturecapital" in thin
    assert "#startups" in thin


def test_endings_ask_for_a_share_or_a_save_and_drop_the_yes_no_prompt():
    for line in captions.DEFAULT_VARIANTS:
        low = line.lower()
        assert low.startswith("send this") or low.startswith("save this")
        assert "yes or no" not in low
        assert "comment" not in low
        assert captions.service_price_hit(line) is None if hasattr(captions, "service_price_hit") else "$" not in line
    assert captions.closing_line({"question": "Would you trust an AI to police AI? Yes or no?"}) == "\n\nWould you trust an AI to police AI?"
    assert captions.closing_line({"question": "The checks left the shovel maker."}) == "\n\nThe checks left the shovel maker."
    assert captions.closing_line({}) == ""
    for marker, line in zip(growth.CTA_MARKERS, captions.DEFAULT_VARIANTS):
        assert line.startswith(marker)


def test_format_tags_reserve_investor_map_and_skip_tiktok_carousel():
    assert "investor-map" in story.RESERVED_FORMATS
    assert "tiktok-carousel" in story.RESERVED_FORMATS
    assert story.test_format_for("OpenAI led the round", "deal") == "famous-stake"
    assert story.test_format_for("Tesla acquired the lab for $2 billion", "deal") == "famous-stake"
    assert story.test_format_for("a niche seed round", "deal") == "deal"
    assert story.test_format_for("OpenAI founded the lab in a garage", "origin") == "origin"
    assert story.test_format_for("anything", "investor-map") == "investor-map"
    assert story.test_format_for("anything", "tiktok-carousel") == "deal"
    ep = {"scriptVariant": "story-shape", "testFormat": "famous-stake"}
    assert story.marker_lines(ep) == ["Variant: story-shape", "Format: famous-stake"]


def test_origin_is_opt_in_and_needs_a_sourced_famous_founding():
    assert formats.origin_enabled({}) is False
    assert formats.origin_enabled({"writer": {"formats": {"origin": {"enabled": False}}}}) is False
    assert formats.draft_origin({"writer": {}}) is None
    assert not hasattr(formats, "draft_investor_map")
    assert formats.origin_candidate({"title": "How Nvidia started", "summary": "founded in a Denny's"})
    assert not formats.origin_candidate({"title": "PipeCo raises", "summary": "B2B infrastructure"})
    assert not formats.origin_candidate({"title": "Nvidia expands a data center", "summary": "no founding fact"})


SOURCE = ("Baseten closed a $3B Series G months after its Series F, at a $30B valuation. "
          "Sands Capital of Arlington and Altimeter Capital of Menlo Park led. "
          "It is the plumbing underneath AI products, not the products themselves.")


def test_hook_names_must_be_in_the_source_and_the_line_is_not_a_verdict():
    assert story.unsourced_hook_nouns("$30B VALUATION. MONTHS AFTER ITS LAST ROUND.", SOURCE) == []
    assert story.unsourced_hook_nouns("BASETEN. $3B SERIES G.", SOURCE) == []
    assert story.unsourced_hook_nouns("Baseten raised three billion dollars.", SOURCE) == []
    missing = [n.lower() for n in story.unsourced_hook_nouns("NVIDIA DIDN'T BACK IT. IT PAID OFF.", SOURCE)]
    assert "nvidia" in missing
    spoken = [n.lower() for n in story.unsourced_hook_nouns("Nvidia didn't back Baseten.", SOURCE)]
    assert "nvidia" in spoken and "baseten" not in spoken
    assert story.hook_judgment("IT PAID OFF.")
    assert story.hook_judgment("That round paid off.")
    assert not story.hook_judgment("$30B VALUATION. MONTHS AFTER ITS LAST ROUND.")
    assert not story.hook_judgment("Baseten raised three billion dollars.")


WHITE_CIRCLE = (
    "AI safety startup White Circle raises $60m at a $500m valuation. "
    "Former OpenAI staff joined the round."
)


def test_white_circle_possessive_and_ordinary_words_are_not_false_names():
    entities = ["White Circle"]
    assert story.unsourced_hook_nouns("OPENAI'S INSIDERS.", WHITE_CIRCLE, entities=entities) == []
    assert story.unsourced_hook_nouns("OpenAI’s staff backed White Circle.", WHITE_CIRCLE, entities=entities) == []
    assert story.unsourced_hook_nouns("ANGELS BACKED WHITE CIRCLE.", WHITE_CIRCLE, entities=entities) == []
    assert story.unsourced_hook_nouns("$60M VALUATION. MONTHS AFTER ITS LAST ROUND.", WHITE_CIRCLE, entities=entities) == []
    missed = story.unsourced_hook_nouns("NVIDIA DIDN'T BACK WHITE CIRCLE.", WHITE_CIRCLE, entities=entities)
    assert [n.lower() for n in missed] == ["nvidia"]
    narr, hook = story.safe_hook("White Circle", "$60M", "Seed")
    assert narr.startswith("White Circle raised $60M")
    assert story.hook_judgment(hook) is False
    assert story.unsourced_hook_nouns(hook, WHITE_CIRCLE, entities=entities) == []
    assert story.unsourced_hook_nouns(narr, WHITE_CIRCLE, entities=entities) == []


def test_titles_and_youtube_summary_and_the_name_lead():
    deal = {"format": "deal", "company": {"name": "Baseten"},
            "investors": [{"name": "Altimeter", "lead": True}],
            "deal": {"amount": "$3B"},
            "scenes": [{"narration": "Baseten raised three billion dollars. Months after its last round."},
                       {"narration": "It is the plumbing under AI products, not the products themselves."}]}
    assert story.curiosity_title(deal) == "Why did Altimeter back Baseten?"
    origin = {"format": "origin", "company": {"name": "Nvidia"}, "investors": [], "hookText": "NVIDIA"}
    assert story.curiosity_title(origin) == "How did Nvidia start?"
    summary = story.youtube_description(deal)
    assert summary.startswith("Baseten raised three billion dollars.")
    assert "Send this" not in summary
    assert "Not investment advice." in summary
    named = {"format": "deal", "company": {"name": "Nvidia"}, "investors": [], "hookText": "NVIDIA"}
    backed = {"format": "deal", "company": {"name": "White Circle"}, "investors": [{"name": "OpenAI", "lead": True}], "hookText": "OPENAI"}
    plain = {"format": "deal", "company": {"name": "PipeCo"}, "investors": [], "hookText": "A ROUND CLOSED"}
    assert story.lead_frame(named) == "name" and story.hook_logo(named) is True
    assert story.lead_frame(backed) == "name" and story.hook_logo(backed) is False
    assert story.lead_frame(plain) == "place"
    assert story.lead_frame(origin) == "place"


def test_acquisition_keywords_and_the_cnbc_list_skip_rate_headlines():
    assert is_funding("Tesla and SpaceX call off merger over valuation", ["merger"])
    assert is_funding("Amazon snaps up Decart", ["snaps up"])
    cnbc = {"keywords": ["acquires", "acquired", "acquisition", "merger", "funding", "valuation"]}
    assert "raises" not in keywords_for(cnbc, {"sources": {"funding_keywords": ["raises"]}})
    assert not is_funding("The Fed raises rates again", keywords_for(cnbc, {}))
    assert is_funding("A merger fight over the valuation", keywords_for(cnbc, {}))


def test_config_freezes_the_morning_slot_and_keeps_origin_off():
    cfg = yaml.safe_load((Path(__file__).resolve().parent.parent / "config.example.yaml").read_text())
    deal = cfg["posting"]["time_test"]["deal"]
    assert deal[0] == "07:30"
    assert len(deal) <= 2
    assert cfg["writer"]["formats"]["origin"]["enabled"] is False
    assert cfg["writer"]["script"]["mode"] == "ab"
    assert cfg["writer"]["script"]["story_shape"]["min_words"] == 170
    assert cfg["writer"]["script"]["story_shape"]["voice_speed"] == 0.96
    feeds = {f["name"]: f["url"] for f in yaml.safe_load((Path(__file__).resolve().parent.parent / "sources.yaml").read_text())["feeds"]}
    assert feeds["NYT DealBook"] == "https://rss.nytimes.com/services/xml/rss/nyt/Dealbook.xml"
    assert feeds["TechCrunch M&A"].endswith("/mergers-and-acquisitions/feed/")
    assert "raises" not in feeds and "raises" not in {tuple(f.get("keywords") or []) for f in yaml.safe_load(
        (Path(__file__).resolve().parent.parent / "sources.yaml").read_text())["feeds"] if f["name"] == "CNBC Finance"}.pop()
