"""Drawn beats written by Opus 5.6: one bespoke canvas scene for the sentence that is easier to see than to say.

Today a Short's [explain] lines get one of five template diagrams (flow, stack, compare, checklist, meter) from the
Sonnet shot planner, and the hand-drawn Animate pieces in capitalmap/animate/pieces are written by hand. Opus 5.6 is
sold as good at writing animated explainers in code, so this asks it to write the piece itself: src/scenes.js for the
Animate skill, in the capmap-beige style, timed to the narration's words. CI builds, renders and reviews it for free
(Chromium and ffmpeg on the runner). If the build or the review fails, Opus gets one fix round; if that fails too, the
caller keeps the template diagram, so every publish still has its diagram (Santi, Dec 13).

Off by default. attach() runs after the shot planner for the formats in config drawn_beats.formats (YC and breakdown),
only when drawn_beats.enabled is true or the repo variable CAPMAP_DRAWN_BEATS is "on". It draws one beat a video.
Cost: the Arondite test (Dec 22) was one call, $0.45; a fix round adds about as much again, so $0.45 to $0.90 a beat.

    python -m capmap.drawn capitalmap/tests/fixtures/drawn-job-arondite.json capitalmap/animate/drawn-runs/arondite
    python -m capmap.drawn ... --fix review.txt    # the one fix round, fed the build or review output
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from pydantic import BaseModel, Field

from .write import PROD_MODEL, _client

ROOT = Path(__file__).resolve().parents[2]  # the repo
SKILL = ROOT / ".claude" / "skills" / "animate"
PIECES = ROOT / "capitalmap" / "animate" / "pieces"
STYLES = ROOT / "capitalmap" / "animate" / "styles"
RUNS = ROOT / "capitalmap" / "animate" / "drawn-runs"  # pipeline pieces (gitignored); under animate/ so the build finds styles/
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
    "- Open full: the first frame already shows the page with the beat's main object or headline drawn, never "
    "an empty page or empty placeholder boxes, and something moves by 0.3 s.\n"
    "- Story order, not word order: draw what happened first first (the cause before the effect, the contract "
    "before the money). If the sentence names the result before its cause, draw the cause in the opening second "
    "and land the result on its word or at the end. Reveals may come with their word or before it, never earlier "
    "than the thing that caused them.\n"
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


DEFAULTS = {"enabled": False, "formats": ["yc", "breakdown"], "min_sec": 3.0, "max_sec": 9.0}


def settings(cfg) -> dict:
    s = {**DEFAULTS, **(cfg.get("drawn_beats") or {})}
    if os.environ.get("CAPMAP_DRAWN_BEATS", "").strip().lower() == "on":
        s["enabled"] = True
    return s


def choose(ep: dict, lo: float, hi: float) -> tuple[int, int] | None:
    """(scene index, shot index) of the beat to draw: the longest template diagram between lo and hi seconds,
    in a deal scene first (the page the explain lines sit on), else in the take."""
    best, key = None, None
    for si, sc in enumerate(ep.get("scenes", [])):
        for bi, b in enumerate(sc.get("shots") or []):
            d = b.get("diagram") or {}
            if b.get("kind") != "diagram" or d.get("kind") in (None, "none") or b.get("drawn"):
                continue
            dur = float(b["to"]) - float(b["from"])
            if not lo <= dur <= hi or float(b["from"]) < 1.0:  # not while the page is still opening
                continue
            k = (sc.get("kind") == "deal", dur)
            if key is None or k > key:
                best, key = (si, bi), k
    return best


def look_of(cfg, ep: dict) -> str:
    """The video's look: the episode's own, else render.look in config, else classic (see render.py)."""
    return ep.get("look") or (cfg.get("render") or {}).get("look") or "classic"


STYLE_FOR_LOOK = {"classic": "capmap-beige", "pastel": "capmap-pastel"}


def job_for(ep: dict, si: int, bi: int, style: str = "capmap-beige") -> dict:
    sc, b = ep["scenes"][si], ep["scenes"][si]["shots"][bi]
    t0, t1 = float(b["from"]), float(b["to"])
    words = [{"text": w["text"], "start": round(max(0.0, w["start"] - t0), 2)}
             for w in sc.get("words") or [] if t0 - 0.05 <= w["start"] < t1 - 0.05]
    sentence = (b.get("text") or " ".join(w["text"] for w in words)).strip()
    return {"name": f"{ep['id']}-{si}-{bi}", "style": style, "sentence": sentence, "words": words,
            "duration": round(t1 - t0, 2),
            "script": "\n".join(f"[{s['kind']}] {s.get('narration', '')}" for s in ep.get("scenes", []))}


def _node(args: list[str], log_file: Path) -> bool:
    with log_file.open("a") as f:
        return subprocess.run(["node", *args], stdout=f, stderr=subprocess.STDOUT, cwd=ROOT).returncode == 0


def render_piece(piece: Path, log_file: Path) -> bool:
    """Build, render and review a piece with the Animate skill's tools. True when it rendered with no FAIL or WARN."""
    log_file.write_text("")
    tools = SKILL / "tools"
    if not _node([str(tools / "build.mjs"), str(piece)], log_file):
        return False
    if not _node([str(tools / "export.mjs"), str(piece), "--no-audio", "--workers", "2"], log_file):
        return False
    _node([str(tools / "review.mjs"), str(piece)], log_file)
    bad = re.search(r"^\s*(FAIL|WARN)\b", log_file.read_text(), re.M)
    return (piece / "renders" / "final.mp4").exists() and not bad


def attach(cfg, ep: dict, log=print) -> dict:
    """Swap one template diagram for a beat Opus 5.6 draws. Never fails the render: on any problem the template stays,
    so every publish keeps its diagram (Santi, Dec 13)."""
    s = settings(cfg)
    if not s["enabled"] or ep.get("format") not in s["formats"]:
        return ep
    at = choose(ep, float(s["min_sec"]), float(s["max_sec"]))
    if not at:
        log("  drawn beat: no template diagram of the right length; keeping the templates")
        return ep
    if not shutil.which("node"):
        log("  drawn beat: no Node.js here; keeping the template diagram")
        return ep
    # The drawn beat is drawn on the same page as the video around it: beige for classic, dark green for pastel.
    job = job_for(ep, *at, style=STYLE_FOR_LOOK.get(look_of(cfg, ep), "capmap-beige"))
    piece = RUNS / job["name"]
    review = piece.parent / f"{job['name']}.review.txt"
    try:
        piece.parent.mkdir(parents=True, exist_ok=True)
        draw(job, piece, log=log)
        ok = render_piece(piece, review)
        if not ok:
            log("  drawn beat: the first try had problems; one fix round")
            draw(job, piece, fix=review.read_text(), log=log)
            ok = render_piece(piece, review)
        if not ok:
            log(f"  drawn beat: still problems after the fix round; keeping the template diagram ({review.name})")
            return ep
        dest = Path(cfg["render"]["video_dir"]) / "public" / "drawn" / f"{job['name']}.mp4"
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(piece / "renders" / "final.mp4", dest)
    except Exception as e:  # noqa: BLE001  the template diagram is always there to fall back on
        log(f"  drawn beat left out: {type(e).__name__}: {str(e)[:160]}")
        return ep
    ep["scenes"][at[0]]["shots"][at[1]]["drawn"] = f"drawn/{dest.name}"
    log(f"  drawn beat: '{job['sentence'][:70]}' ({job['duration']}s) drawn by {PROD_MODEL}")
    return ep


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
