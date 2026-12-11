"""How/Why script shape and the post copy that goes with it. No network, no paid APIs."""
from capmap.captions import post_title, side_prompt, topic_hashtags
from capmap.write import STYLE


DEAL = {
    "company": {"name": "White Circle", "what": "security for AI agents", "city": {"name": "Paris"}},
    "kicker": "SEED · AI SECURITY",
    "deal": {"amount": "$60M", "round": "Seed"},
    "investors": [{"name": "OpenAI", "lead": True}],
    "format": "deal",
}


def test_the_writer_schema_asks_for_a_visual_every_few_seconds():
    from capmap.write import Draft
    desc = Draft.model_fields["visuals"].description or ""
    assert "2 to 4" in desc
    assert "callout" in desc


def test_a_missing_or_broken_beat_list_does_not_drop_the_draft():
    from capmap.write import CityRef, Draft, InvestorOut, SceneOut
    base = dict(
        usable=True, skip_reason="", company_name="White Circle", company_what="AI security",
        company_city=CityRef(name="Paris", country="FR"), company_site="", round="Seed",
        amount_usd_millions=60, amount_display="$60M", amount_evidence="raised 60", valuation_display="",
        investors=[InvestorOut(name="OpenAI", lead=True, city=CityRef(name="San Francisco", country="US"), city_from_knowledge=False)],
        kicker="SEED", headline="OpenAI angels", hook_text="OPENAI ANGELS", cover_word="BACKED.",
        chart_title="", chart_points=[], chart_footnote="", take="The checks moved.", question="People backed it.",
        first_comment="Send this to a founder who is raising.",
        scenes=[SceneOut(kind="hook", narration="People from OpenAI backed White Circle.")],
        facts_to_check=[],
    )
    assert Draft.model_validate(base).visuals == []
    assert Draft.model_validate({**base, "visuals": "not a list"}).visuals == []
    mixed = Draft.model_validate({**base, "visuals": [
        {"at_seconds": "soon", "kind": "nope", "text": "x"},
        "nope",
        {"at_seconds": 4.5, "kind": "callout", "text": "Paris", "place": "Paris"},
    ]})
    assert [b.text for b in mixed.visuals] == ["Paris"]
    assert mixed.company_name == "White Circle"


def test_the_prompt_asks_for_a_puzzle_a_rehook_and_a_loop():
    assert "How or Why" in STYLE
    assert "75%" in STYLE
    assert "No end card" in STYLE
    assert "replay" in STYLE
    # The voiceover does not end on a bolted-on yes/no. That prompt is for the post.
    assert "yes/no bolted" in STYLE


def test_post_title_is_a_how_or_why_with_the_template_mark():
    title = post_title(DEAL)
    assert title.startswith("Why did OpenAI back White Circle")
    assert title.endswith("… 🤯")
    assert "$299" not in title


def test_topic_hashtags_are_specific_and_not_the_generic_set():
    tags = topic_hashtags(DEAL)
    assert 4 <= len(tags) <= 5
    low = {t.lower() for t in tags}
    assert "#whitecircle" in low
    assert "#openai" in low
    assert "#startups" not in low
    assert "#funding" not in low
    assert "#tech" not in low
    assert "#venturecapital" not in low


def test_side_prompt_picks_two_sides_and_names_no_price():
    assert side_prompt(DEAL) == "Team OpenAI or Team White Circle?"
    bare = side_prompt({"company": {"name": "Baseten"}, "investors": []})
    assert bare == "Team Baseten or the rest of the field?"
    assert "$" not in side_prompt(DEAL)
    assert "$" not in bare
