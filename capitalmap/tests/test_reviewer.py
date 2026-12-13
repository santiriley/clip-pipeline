from types import SimpleNamespace

from capmap.crew import reviewer
from capmap.write import Draft


def _draft():
    return Draft.model_construct(
        headline="Valkai hits $1.5B", hook_text="$250M ROUND", amount_display="", round="Series C",
        scenes=[SimpleNamespace(kind="hook", narration="Valkai just raised $250M"),
                SimpleNamespace(kind="deal", narration="Investors value it at one point five billion dollars now")],
        hook_variants=[SimpleNamespace(angle="cause", narration="old", hook_text="OLD")])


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
