"""Script reviewer: the fact-checker and script editor in one Opus pass at high effort, after the writer.

The writer researches and writes in one go, and its mistakes are the kind a second reader catches: a total raised
told as if it were this round, a deal that is still under way told as done, a title someone has left, an old round
told as today's news. The reviewer reads the finished script against the sources (and the researcher's fact pack),
lists what is wrong, and hands back the same script with only those lines fixed. Length, order and voice stay.

It fails open: if the call errors or declines, or the fixed script would break the writer's own checks, the writer's
script is used unchanged. Notes from a person (a preview's --notes) are passed in and must be followed.
"""
from pydantic import BaseModel, Field

MODEL, EFFORT = "claude-opus-5-5", "high"
SOURCE_CHARS = 9000  # per article
WORD_SLACK = 0.15  # the fixed narration must stay within 15% of the original length

RULES = """You are the fact-checker and script editor for Capital Map, short videos (about 60 seconds, voiced) that
explain one startup funding round or one YC startup. A writer has finished a script. Check every spoken line, the
on-screen hook text and the headline against the sources, then fix only what is wrong.

Check, line by line:
- Every number, name, title, date and claim is stated in a source. Anything not stated is cut or softened to what is.
- The amount is this round's amount. A total raised to date, a valuation, or an earlier round must be named as such
  ("it has raised $250M in total", never "$250M round" or "raised $250M" when the round itself is undisclosed).
- Tense matches the sources: a deal, deployment, sale or contract that is under way, planned or reported must not be
  told as finished. People's titles are current: someone who stepped down is "former".
- Timing is honest: a round announced weeks ago is not told as today's news; say when it was announced when that
  matters.
- Cause and effect: "because" or "so" only when a source links the two events.
- Nothing is a judgment the sources do not make (best, biggest, first) unless a source says it.
- The amount chip and the investor list are on screen too. Say whether the chip's amount is this round's money. If it
  is not (a total raised, several rounds added up, a valuation), give amount_label: what the amount is in 1 to 3
  words, e.g. "TOTAL RAISED", "PRE-SEED TOTAL". List in lead_investors only the investors a source says led this
  round, spelled as in INVESTORS; leave it empty when no source names a lead.

- The on-screen take and the closing question are on screen too and follow the same rules. When you change the last
  scene's narration, make the question match its fixed last line and the take match its fixed point.

Then edit: keep the scene order, scene kinds and roughly the same number of words in each scene; keep the writer's
voice and hook angle; change the fewest words that make each line true. Do not add new facts. Hook variants follow the
same rules as the main hook. If nothing is wrong, return the script unchanged and an empty issue list."""


class Issue(BaseModel):
    line: str = Field(description="The words as the writer wrote them")
    problem: str = Field(description="What is wrong, citing the source")
    fix: str = Field(description="The corrected words")


class SceneFix(BaseModel):
    kind: str
    narration: str


class VariantFix(BaseModel):
    angle: str
    narration: str
    hook_text: str


class Review(BaseModel):
    issues: list[Issue]
    hook_text: str
    headline: str
    scenes: list[SceneFix]
    hook_variants: list[VariantFix]
    take: str = ""
    question: str = ""
    amount_is_this_round: bool = True
    amount_label: str = ""
    lead_investors: list[str] = []


def _script(d) -> str:
    out = [f"HEADLINE (on screen): {d.headline}", f"HOOK TEXT (on screen): {d.hook_text}",
           f"AMOUNT CHIP: {d.amount_display} {d.round}",
           "INVESTORS: " + ", ".join(f"{i.name}{' (lead)' if i.lead else ''}" for i in d.investors)]
    out += [f"SCENE {i + 1} [{s.kind}]: {s.narration}" for i, s in enumerate(d.scenes)]
    out += [f"TAKE (on screen): {d.take}", f"QUESTION (last spoken line, on screen): {d.question}"]
    out += [f"HOOK VARIANT [{v.angle}]: {v.narration} | ON SCREEN: {v.hook_text}" for v in d.hook_variants]
    return "\n".join(out)


def sources_text(texts: list[tuple[str, str]], pack: str = "", limit: int = SOURCE_CHARS) -> str:
    """[(name, body)] as SOURCE blocks, plus the researcher's fact pack when there is one. `limit` is per source
    (a breakdown passes the whole transcript, or the checker calls true claims from minute 40 unsourced)."""
    out = []
    for name, body in texts:
        if (body or "").strip():
            out += [f"SOURCE: {name}", body.strip()[:limit], ""]
    if pack:
        out += [pack]
    return "\n".join(out)


def _norm(s: str) -> str:
    return "".join(ch for ch in (s or "").lower() if ch.isalnum())


def _words(s: str) -> int:
    return len(s.split())


def apply(d, r: Review):
    """The draft with the review's fixes, or None when the fix changes the script's shape (fail open)."""
    if [s.kind for s in r.scenes] != [s.kind for s in d.scenes]:
        return None
    before = sum(_words(s.narration) for s in d.scenes)
    after = sum(_words(s.narration) for s in r.scenes)
    if before and abs(after - before) > WORD_SLACK * before:
        return None
    if not r.hook_text.strip() or not r.headline.strip() or any(not s.narration.strip() for s in r.scenes):
        return None
    new = d.model_copy(deep=True)
    new.hook_text, new.headline = r.hook_text.strip(), r.headline.strip()
    for s, f in zip(new.scenes, r.scenes):
        s.narration = f.narration.strip()
    if r.take.strip():
        new.take = r.take.strip()
    if r.question.strip():
        new.question = r.question.strip()
    if not r.amount_is_this_round and r.amount_label.strip():
        new.round = r.amount_label.strip().upper()[:24]
    named = {_norm(n) for n in r.lead_investors}
    for i in new.investors:  # only clears a lead the sources don't support; never makes a new one
        if i.lead and _norm(i.name) not in named:
            i.lead = False
    by_angle = {v.angle: v for v in r.hook_variants}
    for v in new.hook_variants:
        f = by_angle.get(v.angle)
        if f and f.narration.strip() and f.hook_text.strip():
            v.narration, v.hook_text = f.narration.strip(), f.hook_text.strip()
    return new


def review(messages, d, sources: str, notes: str = "", log=print):
    """(fixed draft, issues). On any failure: (d, []). One Opus call through write._client().messages."""
    content = f"SOURCES:\n{sources}\n\nSCRIPT:\n{_script(d)}"
    if notes.strip():
        content += ("\n\nNOTES FROM THE EDITOR (a person). Follow them where the sources allow:\n" + notes.strip())
    try:
        msg = messages.parse(model=MODEL, max_tokens=16000, output_config={"effort": EFFORT},
                             purpose="reviewer", system=RULES, messages=[{"role": "user", "content": content}],
                             output_format=Review)
    except Exception as e:
        log(f"  reviewer: skipped ({type(e).__name__})")
        return d, []
    r = msg.parsed_output
    if msg.stop_reason == "refusal" or not r:
        log(f"  reviewer: no usable answer (stop: {msg.stop_reason})")
        return d, []
    new = apply(d, r)
    if new is None:
        log("  reviewer: its fix changed the script's shape or length; kept the writer's script")
        return d, []
    for i in r.issues:
        log(f"  reviewer fixed: '{i.line[:90]}' -> '{i.fix[:90]}' ({i.problem[:120]})")
    if not r.issues:
        log("  reviewer: no issues")
    return new, r.issues
