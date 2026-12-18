"""Two-stage episodes (January 2027 rhythm). A draft day writes short text pitches only: the story, the angle, the
hook and the key facts, from the same sourcing and research the writer uses. Nothing is scripted, voiced or
rendered until Santi picks a pitch on the drafts issue; then `script()` writes the full episode (writer, reviewer),
and the usual make() renders, checks and schedules it. Investor maps are built by code and stay as they are."""
import re
from datetime import datetime

from pydantic import BaseModel, Field

from .fetch import article_text, corroborate, mark
from .notes import skipped
from . import story

MIN_TEXT = 1200


class Pitch(BaseModel):
    usable: bool = Field(description="False when the sources can't carry a 45-60 second episode")
    skip_reason: str = ""
    company: str
    amount: str = Field(description="as the source states it, e.g. '$40M'; '' if not stated")
    round: str = ""
    lead_investor: str = ""
    angle: str = Field(description="one sentence: the story this episode tells, not a summary of the round")
    hook: str = Field(description="the first spoken line, under 20 words, a sourced fact or tension")
    key_facts: list[str] = Field(description="3-5 facts the script would stand on, each ending with its outlet in ()")
    why_it_travels: str = Field(description="one sentence: why someone outside venture would watch to the end")
    appeal: int = Field(description="1-10: how likely this is to be the best deal episode of the week")


PITCH_RULES = (
    "You are pitching one Capital Map episode to the editor, who will pick the strongest pitch of the week. Do not "
    "write the script. Every fact must come from the articles and research notes given, with its outlet named. "
    "The angle is the story (a reversal, a race, a bet, a number that surprises), never 'X raised Y'. Be honest in "
    "appeal: a routine round is a 4. Set usable to false when the sources are thin, the company is outside the US "
    "or Europe, or the round can't be confirmed."
)


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40]


def _save(cfg, ep: dict) -> None:
    from . import write
    write.save_draft(cfg, ep, {"status": "draft", "pick_reason": ep["pitch"].get("why_it_travels", "")})


def _episode(kind: str, ep_id: str, title: str, url: str, source: str, pitch: dict, payload: dict) -> dict:
    """A pitch saved where drafts live, so the digest numbers it and `approve N` reaches it."""
    return {"id": ep_id, "format": "pitch", "pitchKind": kind, "title": title,
            "company": {"name": pitch.get("company") or title}, "source": {"name": source, "url": url},
            "pitch": pitch, "payload": payload, "scenes": []}


def deal_pitches(cfg, log=print, target: int | None = None) -> list[dict]:
    """The week's deal candidates as pitches, best sourced first. Same sourcing bar as write.draft_day."""
    from . import write
    w = cfg.get("writer", {})
    target = target or w.get("target_drafts", 3)
    base = w.get("lookback_hours", 30)
    windows = w.get("widen_lookback_hours", [base, 54, 78])
    out: list[dict] = []
    for hours, leads in [(h, False) for h in windows] + [(24 * 7, True)]:
        if len(out) >= target:
            break
        chosen = write.pick(cfg, log, n=max(6, 3 * (target - len(out))), lookback=hours, leads=leads)
        log(f"  {'portfolio pool' if leads else f'window {hours}h'}: {len(chosen)} candidates, need {target - len(out)} more")
        for item in chosen:
            if len(out) >= target:
                break
            ep = None
            try:
                ep = deal_pitch(cfg, item, log)
            except Exception as e:
                skipped(f"{item['title'][:60]}: pitch failed ({type(e).__name__})", log)
            mark(cfg, {item["id"]}, "pitched" if ep else "skipped")
            if ep:
                out.append(ep)
    if len(out) < target:
        log(f"  only {len(out)} of {target} deal pitches passed the checks")
    return out


def deal_pitch(cfg, item: dict, log=print) -> dict | None:
    from . import write
    if (item.get("company") or "").strip().lower() in write.covered(cfg):
        skipped(f"{item.get('company')} was already covered", log)
        return None
    text = article_text(cfg, item["url"])
    if cfg.get("crew", {}).get("screener", True):
        from .crew.screener import screen
        verdict = screen(write._client().messages, item, text, write.covered(cfg))
        if verdict and not verdict.keep:
            skipped(f"{item['title'][:60]}: screener dropped it ({verdict.kind}: {verdict.reason[:80]})", log)
            return None
    extra = corroborate(cfg, item, item.get("company", ""), investor=item.get("lead_investor", ""), log=log)
    if len(text or "") < MIN_TEXT and not extra:
        skipped(f"{item['title'][:60]}: no open source with a full article", log)
        return None
    pack = ""
    if cfg.get("crew", {}).get("researcher", True):
        from .crew.researcher import notes as pack_block
        from .crew.researcher import research
        pack = pack_block(research(write._client().messages, item, text, extra))
    others = "".join(f"\n\nALSO REPORTED BY {e['source']} ({e['url']}):\n{e['text'][:6000]}" for e in extra)
    msg = write._client().messages.parse(
        model=cfg.get("writer", {}).get("model", "claude-opus-5-5"),
        max_tokens=3000,
        output_config={"effort": "low"},
        purpose="pitch",
        system=write.STYLE + "\n" + PITCH_RULES,
        messages=[{"role": "user", "content": (
            f"SOURCE: {item['source']}\nURL: {item['url']}\nPUBLISHED: {item['published'][:10]}\nHEADLINE: {item['title']}\n"
            f"PICKER'S REASON: {item.get('pick_reason', '')}\n\nARTICLE TEXT:\n{(text or '')[:12000]}{others}\n\n{pack}")}],
        output_format=Pitch,
    )
    p = msg.parsed_output
    if msg.stop_reason == "refusal" or not p:
        skipped(f"{item['title'][:60]}: pitch declined (stop: {msg.stop_reason})", log)
        return None
    if not p.usable:
        skipped(f"{item['title'][:60]}: {p.skip_reason}", log)
        return None
    ep = _episode("deal", f"{datetime.now():%Y-%m-%d}-pitch-{_slug(p.company)}", p.company, item["url"], item["source"],
                  p.model_dump(), {"item": item})
    _save(cfg, ep)
    log(f"  pitched: {p.company} ({p.amount} {p.round}), appeal {p.appeal}")
    return ep


def yc_pitches(cfg, log=print, n: int = 3) -> list[dict]:
    """The week's "Explaining this YC startup" candidates: the picker's top n, as pitches (no script yet)."""
    from . import yc
    y = cfg.get("writer", {}).get("yc", {})
    pool = yc.candidates(cfg, months=y.get("months", 24), log=log)
    out = []
    for c, p in yc.pick(cfg, pool, n=n, log=log):
        pitch = {"company": c["name"], "amount": "", "round": yc.short_batch(c.get("batch", "")), "lead_investor": "Y Combinator",
                 "angle": c.get("one_liner", ""), "hook": "", "key_facts": [x for x in [
                     (c.get("long_description") or "")[:280], f"Batch {c.get('batch', '')}, {c.get('all_locations', '')}",
                     f"Team size {c.get('team_size') or '?'}"] if x.strip(", ")],
                 "why_it_travels": p.reason, "appeal": p.appeal}
        ep = _episode("yc", f"{datetime.now():%Y-%m-%d}-pitch-yc-{_slug(c['name'])}", c["name"],
                      c.get("url") or f"https://www.ycombinator.com/companies/{c['slug']}", "Y Combinator", pitch,
                      {"slug": c["slug"]})
        _save(cfg, ep)
        out.append(ep)
        log(f"  YC pitched: {c['name']} (appeal {p.appeal})")
    return out


def digest_lines(n: int, ep: dict) -> list[str]:
    p = ep["pitch"]
    label = {"deal": "Deal", "yc": "Explaining this YC startup", "breakdown": "Breakdown"}.get(ep.get("pitchKind"), "Pitch")
    terms = " ".join(x for x in [p.get("amount", ""), p.get("round", "")] if x)
    return [
        f"## {n}. {label}: {p.get('company') or ep['title']}" + (f" ({terms})" if terms else ""),
        f"Source: [{ep['source']['name']}]({ep['source']['url']})" + (f" · lead {p['lead_investor']}" if p.get("lead_investor") else "")
        + f" · appeal {p.get('appeal', '?')}/10",
        "",
        f"> **Angle:** {p.get('angle', '')}",
        *([f"> **Hook:** {p['hook']}"] if p.get("hook") else []),
        f"> **Why it travels:** {p.get('why_it_travels', '')}",
        "",
        *[f"- {f}" for f in p.get("key_facts", [])],
        "",
    ]


def script(cfg, d: dict, log=print) -> str | None:
    """Turn an approved pitch into a full draft (writer + reviewer). Returns the new draft id, or None."""
    from . import write
    ep = d["episode"]
    kind, p, payload = ep.get("pitchKind"), ep["pitch"], ep.get("payload") or {}
    if kind == "deal":
        rules = ("THE EDITOR PICKED THIS PITCH. Build the episode on its angle and open close to its hook, as far as "
                 f"the sources allow.\nAngle: {p.get('angle', '')}\nHook idea: {p.get('hook', '')}")
        item = payload["item"]
        new = write.write_one(cfg, item, log, variant=story.script_variant(cfg, story.ab_index(cfg)), rules=rules)
    elif kind == "yc":
        from . import yc
        new = yc.draft(cfg, log, company=payload["slug"])
    elif kind == "breakdown":
        from . import breakdown  # added by the breakdown format (PR 84)
        new = breakdown.script_from_pitch(cfg, d, log)
    else:
        raise SystemExit(f"{ep['id']}: unknown pitch kind {kind!r}")
    if not new:
        return None
    log(f"  scripted {ep['id']} as {new['id']}")
    return new["id"]


def week_plan(cfg, today: datetime | None = None) -> list[str]:
    """Which episode kinds today's draft run pitches (writer.episodes.<kind>.draft_days)."""
    day = (today or datetime.now()).strftime("%a")
    eps = cfg.get("writer", {}).get("episodes") or {}
    return [k for k, v in eps.items() if day in (v or {}).get("draft_days", [])]
