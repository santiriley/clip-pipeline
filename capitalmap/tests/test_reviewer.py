from types import SimpleNamespace

from capmap.crew import reviewer
from capmap.write import Draft


def _draft():
    return Draft.model_construct(
        headline="Valkai hits $1.5B", hook_text="$250M ROUND", take="A $250M bet", question="Who out-raised biotech?", amount_display="", round="Series C",
        scenes=[SimpleNamespace(kind="hook", narration="Valkai just raised $250M"),
                SimpleNamespace(kind="deal", narration="Investors value it at one point five billion dollars now")],
        hook_variants=[SimpleNamespace(angle="cause", narration="old", hook_text="OLD")],
        investors=[SimpleNamespace(name="Y Combinator", lead=True), SimpleNamespace(name="Index Ventures", lead=True)])


def _review(**kw):
    base = dict(issues=[reviewer.Issue(line="raised $250M", problem="total raised", fix="has raised $250M in total")],
                hook_text="$1.5B VALUATION", headline="Valkai hits $1.5B",
                scenes=[reviewer.SceneFix(kind="hook", narration="Valkai has raised $250M in total"),
                        reviewer.SceneFix(kind="deal", narration="Investors value it at one point five billion dollars now")],
                hook_variants=[reviewer.VariantFix(angle="cause", narration="new", hook_text="NEW")])
    base.update(kw)
    return reviewer.Review(**base)


def test_apply_fixes_lines(monkeypatch):
    d = _draft()
    monkeypatch.setattr(type(d), "model_copy", lambda self, deep=False: _clone(self))
    new = reviewer.apply(d, _review())
    assert new.scenes[0].narration == "Valkai has raised $250M in total"
    assert new.hook_text == "$1.5B VALUATION"
    assert new.hook_variants[0].narration == "new"
    assert d.scenes[0].narration == "Valkai just raised $250M"  # original untouched


def test_apply_rejects_shape_change(monkeypatch):
    d = _draft()
    monkeypatch.setattr(type(d), "model_copy", lambda self, deep=False: _clone(self))
    assert reviewer.apply(d, _review(scenes=[reviewer.SceneFix(kind="hook", narration="x")])) is None


def test_apply_rejects_big_length_change(monkeypatch):
    d = _draft()
    monkeypatch.setattr(type(d), "model_copy", lambda self, deep=False: _clone(self))
    long = " ".join(["word"] * 40)
    r = _review(scenes=[reviewer.SceneFix(kind="hook", narration=long), reviewer.SceneFix(kind="deal", narration=long)])
    assert reviewer.apply(d, r) is None


def test_review_fails_open():
    class Boom:
        def parse(self, **kw):
            raise RuntimeError("down")
    d = _draft()
    assert reviewer.review(Boom(), d, "src", log=lambda *a: None) == (d, [])


def test_review_passes_notes():
    seen = {}

    class Msgs:
        def parse(self, **kw):
            seen.update(kw)
            return SimpleNamespace(stop_reason="refusal", parsed_output=None)
    reviewer.review(Msgs(), _draft(), "src", notes="say total raised", log=lambda *a: None)
    assert "say total raised" in seen["messages"][0]["content"]
    assert seen["model"] == "claude-opus-5-5" and seen["output_config"] == {"effort": "high"}


def _clone(d):
    import copy
    return copy.deepcopy(d)


def test_apply_relabels_a_total_and_clears_unsourced_leads(monkeypatch):
    d = _draft()
    monkeypatch.setattr(type(d), "model_copy", lambda self, deep=False: _clone(self))
    new = reviewer.apply(d, _review(amount_is_this_round=False, amount_label="pre-seed total",
                                    lead_investors=["Index ventures"]))
    assert new.round == "PRE-SEED TOTAL"
    assert [i.lead for i in new.investors] == [False, True]  # YC led nothing the sources say; Index did


def test_apply_keeps_round_when_amount_is_this_rounds(monkeypatch):
    d = _draft()
    monkeypatch.setattr(type(d), "model_copy", lambda self, deep=False: _clone(self))
    new = reviewer.apply(d, _review(lead_investors=["Y Combinator", "Index Ventures"]))
    assert new.round == "Series C" and all(i.lead for i in new.investors)


def test_apply_fixes_take_and_question_and_keeps_them_when_blank(monkeypatch):
    d = _draft()
    monkeypatch.setattr(type(d), "model_copy", lambda self, deep=False: _clone(self))
    new = reviewer.apply(d, _review(take="A $1.5B valuation", question="One round topped that total."))
    assert (new.take, new.question) == ("A $1.5B valuation", "One round topped that total.")
    kept = reviewer.apply(d, _review())
    assert (kept.take, kept.question) == ("A $250M bet", "Who out-raised biotech?")
    assert "QUESTION (last spoken line, on screen): Who out-raised biotech?" in reviewer._script(d)
