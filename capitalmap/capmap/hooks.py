"""Hook test: the same video with up to three openings, one per platform group.

The writer gives each deal three hooks (the main one plus `hookVariants`, at least one cause-and-effect). Only the
hook line is voiced again, in the same voice, and each variant is rendered in full. Each platform group posts one
variant, so no account posts the same video twice, and the variant rotates across groups from one story to the
next so every hook angle gets time on every platform. Each post's caption carries a "Hook:" line, which the view
log reads back (stats.hook_of).

    hooks:
      enabled: true
      groups: [[tiktok], [instagram], [youtube, facebook, x]]
      instagram_trial: false   # post every variant to Instagram as a trial reel instead (needs 200+ followers)
"""
import copy
import html
import re

DEFAULT_GROUPS = [["tiktok"], ["instagram"], ["youtube", "facebook", "x"]]
_LINE = re.compile(r"^Hook: ([a-c]) · ([a-z]+)\s*$", re.M | re.I)


def settings(cfg) -> dict:
    h = dict(cfg.get("hooks") or {})
    return {"enabled": bool(h.get("enabled", False)),
            "groups": [list(g) for g in (h.get("groups") or DEFAULT_GROUPS) if g],
            "instagram_trial": bool(h.get("instagram_trial", False)),
            "graduation": h.get("graduation_strategy", "SS_PERFORMANCE")}


def variants(ep: dict) -> list[dict]:
    """[{id, angle, narration, hookText}]: "a" is the episode's own hook, then the writer's variants."""
    hook = next((s for s in ep.get("scenes", []) if s.get("kind") == "hook"), None)
    if not hook:
        return []
    out = [{"id": "a", "angle": ep.get("hookAngle") or "name", "narration": hook["narration"],
            "hookText": ep.get("hookText", "")}]
    for v in ep.get("hookVariants") or []:
        if v.get("narration", "").strip() and v.get("id") in ("b", "c"):
            out.append({"id": v["id"], "angle": v.get("angle") or "other", "narration": v["narration"].strip(),
                        "hookText": v.get("hookText", "")})
    return out


def line(v: dict) -> str:
    """The caption line the view log reads: 'Hook: b · cause'."""
    return f"Hook: {v['id']} · {v['angle']}"


def hook_of(content: str) -> str:
    """'b:cause' from a post's caption, or '' when the post was not part of a hook test."""
    text = html.unescape(re.sub(r"<[^>]+>", "\n", content or ""))  # Postiz returns posts as HTML
    m = _LINE.search(text)
    return f"{m.group(1).lower()}:{m.group(2).lower()}" if m else ""


def assign(groups: list[list[str]], names: list[str], ids: list[str], rotation: int) -> dict[str, list[str]]:
    """{variant id: [platform names]}. Groups keep only connected platforms; empty groups drop out. Variant k goes to
    group (k + rotation) mod n, so over a few stories every angle lands on every group. With fewer variants than
    groups the spare groups take the main hook ("a"); with one variant, every platform gets it."""
    live = [[n for n in g if n in names] for g in groups]
    live = [g for g in live if g]
    placed = {n for g in live for n in g}
    if not ids:
        return {}
    if len(ids) == 1 or not live:
        return {ids[0]: list(names)}
    out: dict[str, list[str]] = {i: [] for i in ids}
    for gi, g in enumerate(live):
        k = (gi - rotation) % len(live)
        out[ids[k] if k < len(ids) else "a"].extend(g)
    # A connected platform no group names posts the main hook.
    out.setdefault("a", []).extend(n for n in names if n not in placed)
    return {i: ns for i, ns in out.items() if ns}


def variant_episode(ep: dict, v: dict) -> dict:
    """A copy of a narrated episode with variant v's hook. The hook scene still needs voicing (tts.narrate only=)."""
    out = copy.deepcopy(ep)
    out["id"] = f"{ep['id']}-hook-{v['id']}"
    out["hookText"] = v["hookText"] or ep.get("hookText", "")
    out.pop("music", None)  # the bed is rebuilt for the new length
    out.pop("hookVariants", None)
    out["hookAngle"] = v["angle"]
    for s in out["scenes"]:
        if s.get("kind") == "hook":
            s["narration"] = v["narration"]
            for k in ("words", "durationSec", "audio", "audioOffsetSec"):
                s.pop(k, None)
            break
    return out


def hook_index(ep: dict) -> int | None:
    return next((i for i, s in enumerate(ep.get("scenes", [])) if s.get("kind") == "hook"), None)


def make_variants(cfg, ep: dict, log=print, narrate=None, render=None) -> list[dict]:
    """Voice and render every variant after the main one. Returns [{id, angle, file}] for b and c; a failed variant
    is skipped and logged, never blocking the main video."""
    if narrate is None:
        from .tts import narrate
    if render is None:
        from .render import render
    i = hook_index(ep)
    if i is None:
        return []
    out = []
    for v in variants(ep)[1:]:
        try:
            vep = narrate(cfg, variant_episode(ep, v), log, only={i})
            secs = vep["scenes"][i].get("durationSec") or 0
            log(f"  hook {v['id']} ({v['angle']}): {secs:.1f}s, {v['narration']}")
            out.append({"id": v["id"], "angle": v["angle"], "file": render(cfg, vep, log), "episode": vep["id"]})
        except Exception as e:  # noqa: BLE001
            log(f"  hook {v['id']} skipped: {type(e).__name__}: {str(e)[:160]}")
    return out


def extra_hook_chars(ep: dict) -> int:
    """Characters the variants add to the voice bill (ElevenLabs bills the text)."""
    return sum(len(v["narration"]) for v in variants(ep)[1:])
