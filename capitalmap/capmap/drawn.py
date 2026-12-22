"""Drawn beats written by Opus 5.6: one bespoke canvas scene for the sentence that is easier to see than to say.

Today a Short's [explain] lines get one of five template diagrams (flow, stack, compare, checklist, meter) from the
Sonnet shot planner, and the hand-drawn Animate pieces in capitalmap/animate/pieces are written by hand. Opus 5.6 is
sold as good at writing animated explainers in code, so this asks it to write the piece itself: src/scenes.js for the
Animate skill, in the capmap-beige style, timed to the narration's words. CI builds, renders and reviews it for free
(Chromium and ffmpeg on the runner). If the build or the review fails, Opus gets one fix round; if that fails too, the
caller keeps the template diagram, so every publish still has its diagram (Santi, Dec 13).

Off by default and not wired into the daily pipeline: this is the Arondite test on branch claude/opus-drawn-beats.
Cost: about $0.40 a call at list price (Opus 5.6, high effort), so $0.40 to $0.80 a beat. Run it from CI, not here.

    python -m capmap.drawn capitalmap/animate/drawn-test/arondite.json capitalmap/animate/pieces/arondite-opus56
    python -m capmap.drawn ... --fix review.txt    # the one fix round, fed the build or review output
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

from pydantic import BaseModel, Field

from .write import PROD_MODEL, _client

ROOT = Path(__file__).resolve().parents[2]  # the repo
SKILL = ROOT / ".claude" / "skills" / "animate"
PIECES = ROOT / "capitalmap" / "animate" / "pieces"
STYLES = ROOT / "capitalmap" / "animate" / "styles"
EFFORT = "high"  # like the scripts: high, never max (Santi, Dec 13)
MAX_TOKENS = 32000
EXAMPLES = ("baseten", "black-forest-labs")  # hand-drawn pieces shown as the bar; arondite is left out on purpose
# Opus 5.6 keeps visuals simple unless asked; Anthropic's prompting guide for 5.6 gives this exact line.
POLISH = "Make visuals look better."
FPS, W, H = 24, 1080, 1920
SAFE = {"top": 240, "bottom": 420, "right": 140}


class Cue(BaseModel):
    name: str = Field(description="A short identifier, e.g. 'contract', used as TIMELINE.cues.<name> in scenes.js")
    at: float = Field(description="Seconds from the start of the beat, taken from the word times given")


class ShownText(BaseModel):
    text: str = Field(description="Exactly what appears on screen")
    source: str = Field(description="The words of the script it comes from")


class DrawnBeat(BaseModel):
    title: str = Field(description="One line naming the beat, plain words")
    cues: list[Cue] = Field(description="2 to 6 cues; every TIMELINE.cues.<name> that scenes.js reads")
    scenes_js: str = Field(description="The whole of src/scenes.js: defines function scene(), uses only the kit, "
                                       "the style's helpers and TIMELINE.cues")
    on_screen: list[ShownText] = Field(description="Every piece of text the scene draws, with its source words")


def _read(p: Path) -> str:
    return p.read_text(encoding="utf-8")


def reference(style: str = "capmap-beige") -> str:
    """The fixed part of the prompt (cached across the two calls): the kit, the style and two hand-drawn pieces."""
    parts = [
        ("Animate kit core (functions you can call)", SKILL / "kit" / "core.js"),
        (f"Style {style}: notes", STYLES / style / "STYLE.md"),
        (f"Style {style}: kit (helpers you can call)", STYLES / style / "kit.js"),
    ]
    frame = SKILL / "grammar" / "FRAME.md"
    if frame.exists():
        parts.insert(1, ("Frame rules", frame))
    for name in EXAMPLES:
        parts.append((f"Example piece '{name}' (hand-drawn, src/scenes.js and its cues)", PIECES / name / "src" / "scenes.js"))
    out = []
    for label, path in parts:
        out.append(f"<file label=\"{label}\" path=\"{path.relative_to(ROOT)}\">\n{_read(path)}\n</file>")
    return "\n\n".join(out)


SYSTEM = (
    "You write one drawn beat for a Capital Map Short: a 9:16 canvas animation, drawn in code with the Animate kit "
    "and the given style, that plays full screen while the narrator (Simon) says one sentence. You write only "
    "src/scenes.js; the head, renderer and score are fixed. Rules:\n"
    "- Define function scene(). Start with paperSheet(...). Draw with the kit and the style's helpers only "
    "(capText, stamp, inkCard, paint, ink, rrectPts, ev, popS, seg, EZ, RNG, C.*). TT is the time in seconds.\n"
    "- Deterministic: seeded RNG(...) only, never Math.random() or the clock. No URLs, data: URIs, images or fonts.\n"
    f"- Frame {W}x{H} at {FPS} fps. Keep everything inside x 60 to 940 and y 250 to 1500 (the phone UI covers the "
    "rest). Text 34 px or larger. One accent per beat: red for a contract or a date, green for money.\n"
    "- Time every reveal to the word times given, through TIMELINE.cues.<name>; list each cue you read.\n"
    "- Show only what the script says. No numbers, names or claims that are not in the sentence or the script. "
    "No whole sentences on screen: Simon says them. One short card at most.\n"
    "- Something new on screen at least every 3 seconds, and the last second settles so the cut back reads.\n"
    "- One clear idea a viewer gets in a glance, drawn so it reads at phone size. Make visuals look better."
)


def prompt(job: dict, fix: str = "", previous: str = "") -> list[dict]:
    """job: {name, sentence, words: [{text, start}], duration, script, facts?}. fix/previous: the one fix round."""
    words = " ".join(f"{w['text']}@{w['start']:.2f}" for w in job["words"])
    ask = (f"Sentence (the beat plays while Simon says it, {job['duration']:.2f} s):\n{job['sentence']}\n\n"
           f"Word start times, seconds from the start of the beat:\n{words}\n\n"
           f"The whole script, for context only (draw nothing from it that the sentence doesn't need):\n{job['script']}\n")
    if job.get("facts"):
        ask += f"\nChecked facts you may show:\n{job['facts']}\n"
    ask += f"\n{POLISH}"
    content = [{"type": "text", "text": reference(job.get("style", "capmap-beige")),
                "cache_control": {"type": "ephemeral"}},
               {"type": "text", "text": ask}]
    msgs = [{"role": "user", "content": content}]
    if fix:
        msgs += [{"role": "assistant", "content": f"src/scenes.js as I wrote it:\n```js\n{previous}\n```"},
                 {"role": "user", "content": "The build or the review of that piece reported this. Fix every FAIL "
                                             "and WARN and give the whole scenes.js again:\n\n" + fix[-6000:]}]
    return msgs


def head(job: dict, beat: DrawnBeat) -> str:
    """src/head.html for the piece: the hand-made Arondite head with this beat's title, length and cues."""
    tpl = _read(PIECES / "arondite" / "src" / "head.html")
    dur = float(job["duration"])
    cues = json.dumps({c.name: round(c.at, 2) for c in beat.cues})
    title = beat.title.replace("\"", "'").replace("<", "").replace(">", "")
    tpl = tpl.replace("Arondite: a week after the contract, the money", title)
    tpl = re.sub(r"const DURATION = [0-9.]+;", f"const DURATION = {dur:.2f};", tpl)
    tpl = re.sub(r"cues: \{[^}]*\}", f"cues: {cues}", tpl)
    tpl = re.sub(r"//  ARONDITE[^\n]*", f"//  {title.upper()}: {dur:.2f}s drawn beat written by {PROD_MODEL}", tpl)
    return tpl


def write_piece(out: Path, job: dict, beat: DrawnBeat) -> None:
    src = out / "src"
    src.mkdir(parents=True, exist_ok=True)
    dur = float(job["duration"])
    meta = json.loads(_read(PIECES / "arondite" / "piece.json"))
    meta.update(name=out.name, title=beat.title, style=job.get("style", "capmap-beige"),
                storyFormat=f"one drawn beat inside a Capital Map Short, written by {PROD_MODEL}")
    meta["format"].update(duration=round(dur, 2), frames=round(dur * FPS))
    (out / "piece.json").write_text(json.dumps(meta, indent=2) + "\n")
    (src / "head.html").write_text(head(job, beat))
    (src / "scenes.js").write_text(beat.scenes_js.rstrip() + "\n")
    for f in ("bridges.js", "score.js"):  # no bridges, silent score: Simon and the Short's music play over it
        (src / f).write_text(_read(PIECES / "arondite" / "src" / f))
    (out / "on-screen.json").write_text(json.dumps([t.model_dump() for t in beat.on_screen], indent=2) + "\n")


def draw(job: dict, out: Path, fix: str = "", log=print) -> DrawnBeat:
    previous = _read(out / "src" / "scenes.js") if fix and (out / "src" / "scenes.js").exists() else ""
    msg = _client().messages.parse(model=PROD_MODEL, max_tokens=MAX_TOKENS, output_config={"effort": EFFORT},
                                   system=SYSTEM, messages=prompt(job, fix, previous), output_format=DrawnBeat,
                                   purpose="drawn beat fix" if fix else "drawn beat")
    beat = msg.parsed_output
    if beat is None:
        raise RuntimeError(f"no drawn beat (stop reason {msg.stop_reason}); keep the template diagram")
    write_piece(out, job, beat)
    log(f"drawn beat '{beat.title}': {len(beat.scenes_js.splitlines())} lines, cues {[c.name for c in beat.cues]}")
    return beat


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("job", type=Path, help="JSON: name, sentence, words, duration, script")
    ap.add_argument("out", type=Path, help="the piece folder to write")
    ap.add_argument("--fix", type=Path, help="build or review output for the one fix round")
    a = ap.parse_args(argv)
    job = json.loads(a.job.read_text())
    try:
        draw(job, a.out, fix=a.fix.read_text() if a.fix else "")
    except RuntimeError as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
