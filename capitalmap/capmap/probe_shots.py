"""Read-only probe: ask the shot planner for today's stories under a few model settings and report the diagrams it
returns for the [explain] lines. Fetches no pictures, renders nothing, changes no draft (Santi, Dec 13)."""
from . import write
from .broll import ShotPlans, shot_prompt

VARIANTS = [("claude-sonnet-5-5", "medium", 3000), ("claude-sonnet-5-5", "medium", 8000),
            ("claude-opus-5-5", "low", 3000)]


def run(cfg, ids: list[str], log=print) -> None:
    from .write import _client
    for ep_id in ids:
        ep = write.load_draft(cfg, ep_id)["episode"]
        scenes = [s for s in ep["scenes"] if s["kind"] in ("map", "deal", "take") and s.get("words")]
        flat, explain, take_paper, prompt = shot_prompt(ep, scenes)
        log(f"{ep_id}: {len(flat)} sentences, {len(explain)} marked [explain]")
        for model, effort, cap in VARIANTS:
            msg = _client().messages.parse(model=model, max_tokens=cap, output_config={"effort": effort},
                                           messages=[{"role": "user", "content": prompt}], output_format=ShotPlans)
            shots = {s.sentence: s for s in (msg.parsed_output.shots if msg.parsed_output else [])}
            marks = []
            for i in sorted(explain):
                d = shots[i].diagram if i in shots else None
                marks.append("missing" if i not in shots else "null" if d is None else
                             f"{d.kind}({len(d.items)})")
            drawn = sum(1 for i in explain if i in shots and shots[i].diagram and shots[i].diagram.kind != "none"
                        and 1 <= len(shots[i].diagram.items) <= 4)
            u = msg.usage
            log(f"  {model} {effort} max {cap}: stop {msg.stop_reason}, out {u.output_tokens} tok, "
                f"{len(shots)} shots, drawn {drawn}/{len(explain)}: {' '.join(marks)}")
