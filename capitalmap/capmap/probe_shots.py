"""Read-only probe: ask the shot planner for today's stories under a few schema settings and report the diagrams it
returns for the [explain] lines. Fetches no pictures, renders nothing, changes no draft (Santi, Dec 13)."""
from pydantic import BaseModel, Field

from . import write
from .broll import DiagramSpec, ShotPlan, ShotPlans, shot_prompt


class ShotPlanReq(ShotPlan):
    diagram: DiagramSpec = Field(description="Required on every sentence. For sentences marked [explain]: an ink "
                                 "drawing that shows what the sentence says the product does (flow, stack, compare, "
                                 "checklist or meter, 1-4 items). For every other sentence: kind none with no items")


class ShotPlansReq(BaseModel):
    shots: list[ShotPlanReq]


class ExplainDiagram(BaseModel):
    sentence: int = Field(description="Index of a sentence marked [explain]")
    diagram: DiagramSpec


class ShotPlansList(BaseModel):
    shots: list[ShotPlan]
    diagrams: list[ExplainDiagram] = Field(description="One entry for every sentence marked [explain], in order, "
                                           "each an ink drawing of what that sentence says the product does")


MODEL, EFFORT, CAP = "claude-sonnet-5-6", "medium", 6000
VARIANTS = [("optional (live)", ShotPlans), ("required", ShotPlansReq), ("required", ShotPlansReq),
            ("separate list", ShotPlansList), ("separate list", ShotPlansList)]


def run(cfg, ids: list[str], log=print) -> None:
    from .write import _client
    for ep_id in ids:
        ep = write.load_draft(cfg, ep_id)["episode"]
        scenes = [s for s in ep["scenes"] if s["kind"] in ("map", "deal", "take") and s.get("words")]
        flat, explain, take_paper, prompt = shot_prompt(ep, scenes)
        log(f"{ep_id}: {len(flat)} sentences, {len(explain)} marked [explain]")
        for name, schema in VARIANTS:
            msg = _client().messages.parse(model=MODEL, max_tokens=CAP, output_config={"effort": EFFORT},
                                           messages=[{"role": "user", "content": prompt}], output_format=schema)
            out = msg.parsed_output
            shots = {s.sentence: s for s in (out.shots if out else [])}
            if schema is ShotPlansList:
                diags = {d.sentence: d.diagram for d in (out.diagrams if out else [])}
            else:
                diags = {i: s.diagram for i, s in shots.items()}
            marks, drawn = [], 0
            for i in sorted(explain):
                d = diags.get(i)
                marks.append("null" if d is None else f"{d.kind}({len(d.items)})")
                if d is not None and d.kind != "none" and 1 <= len(d.items) <= 4:
                    drawn += 1
            u = msg.usage
            log(f"  {name}: stop {msg.stop_reason}, in {u.input_tokens} out {u.output_tokens} tok, {len(shots)} shots, "
                f"drawn {drawn}/{len(explain)}: {' '.join(marks)}")
