"""The daily review digest: today's drafts as one numbered markdown page (posted as a GitHub issue), and the
"approve 1 3" step that turns picked numbers back into draft ids."""
import json
import re
from datetime import date

from . import write


def digest_path(cfg, day: str | None = None):
    """Per-day mapping, so a later run (or a quiet day) never overwrites the numbers an open issue refers to."""
    return cfg["work_dir"] / (f"digest-{day}.json" if day else "digest.json")


def _pending(cfg, day: str) -> list[dict]:
    drafts = []
    for j in sorted((cfg["work_dir"] / "drafts").glob(f"{day}-*.json")):
        d = json.loads(j.read_text())
        if d["review"]["status"] == "draft":
            drafts.append(d)
    return drafts


def _mapping(cfg, day: str | None) -> dict:
    if day and digest_path(cfg, day).exists():
        return json.loads(digest_path(cfg, day).read_text())["drafts"]
    if day:
        # Issues opened before per-day files existed: rebuild the numbering the same way build() did.
        return {str(n): d["episode"]["id"] for n, d in enumerate(_pending(cfg, day), 1)}
    return json.loads(digest_path(cfg).read_text())["drafts"]


def _roundup(cfg, day: str) -> dict | None:
    p = cfg["work_dir"] / "roundups" / f"{day}-roundup.json"
    if p.exists():
        d = json.loads(p.read_text())
        if d["review"]["status"] == "draft":
            return d
    return None


def _pace(cfg) -> str:
    n = cfg["posting"].get("deals_per_day")
    if not n:
        return ""
    return (f" Up to {n} deal videos go out per day, at least {cfg['posting'].get('min_gap_minutes', 0)} minutes apart; "
            "extra approvals roll to the next day.")


def _breakdown_lines(n: int, ep: dict, rv: dict) -> list[str]:
    """A Breakdown draft in the issue: the talk it explains (no amount, no lead), its hook, take and script."""
    bd = ep.get("breakdown") or {}
    words = sum(len(s["narration"].split()) for s in ep["scenes"])
    out = [
        f"## {n}. The Breakdown: {ep['company']['name']} ({ep['deal']['round']})",
        f"Talk: [{bd.get('title') or ep['source']['name']}]({ep['source']['url']}) · {bd.get('channel', '')}"
        f" · transcript via {bd.get('transcript', '?')} · {words} words (~{round(words / 2.8)}s)",
        "",
        *([f"> **On screen:** {ep['hookText']}"] if ep.get("hookText") else []),
        f"> **Hook:** {ep['scenes'][0]['narration']}",
        *[f"> **Hook {v['id']} ({v['angle']}):** {v['narration']}" for v in ep.get("hookVariants") or []],
        f"> **Take:** {ep['take']}",
        *([f"> **Question:** {ep['question']}"] if ep.get("question") else []),
        *([f"> **Your first comment:** {rv['first_comment']}"] if rv.get("first_comment") else []),
        "",
        *(["**Check:** " + "; ".join(rv["facts_to_check"])] if rv.get("facts_to_check") else []),
        "",
        "<details><summary>Full script</summary>",
        "",
    ]
    out += [f"**{s['kind'].upper()}:** {s['narration']}  " for s in ep["scenes"]]
    return out + ["", "</details>", ""]


def build(cfg, day: str | None = None) -> tuple[str, dict]:
    """Markdown for every still-unreviewed draft from `day` (default today), numbered from 1; the day's
    "Last 24 hours" reel, if there is one, takes the last number."""
    day = day or date.today().isoformat()
    drafts = _pending(cfg, day)
    mapping = {str(n): d["episode"]["id"] for n, d in enumerate(drafts, 1)}
    ru = _roundup(cfg, day)
    if ru:
        mapping[str(len(drafts) + 1)] = "roundup:" + ru["episode"]["id"]
    body = json.dumps({"day": day, "drafts": mapping}, indent=2)
    digest_path(cfg).write_text(body)
    if mapping:
        digest_path(cfg, day).write_text(body)
    if not mapping:
        return f"No usable deals for {day}.", mapping

    every = " ".join(mapping)
    if any(d["episode"].get("format") == "pitch" for d in drafts):
        out = [f"Capital Map pitches for **{day}**. These are text only: nothing is scripted or rendered yet. Pick the "
               "strongest of each kind with `approve` and its numbers (for example `approve 2 5`), or `skip`. Each pick "
               "is then scripted, checked, rendered and scheduled on its episode day.", ""]
    else:
        out = [f"Capital Map drafts for **{day}**. Reply `approve {every}` to render and schedule all of them, list only the "
               f"numbers you want, or `skip`.{_pace(cfg)}", ""]
    for n, d in enumerate(drafts, 1):
        ep, rv = d["episode"], d["review"]
        if ep.get("format") == "investor-map":
            from .investor_map import digest_lines
            out += digest_lines(n, ep, rv)
            continue
        if ep.get("format") == "pitch":  # Jan 2027: a text pitch; the script and render come after `approve`
            from .pitch import digest_lines as pitch_lines
            out += pitch_lines(n, ep)
            continue
        if ep.get("format") == "breakdown":
            out += _breakdown_lines(n, ep, rv)
            continue
        words = sum(len(s["narration"].split()) for s in ep["scenes"])
        dl = ep["deal"]
        terms = f"{dl['amount']} {dl['round']}" + (f" at {dl['valuation']}" if dl.get("valuation") else "")
        leads = " + ".join(i["name"] for i in ep["investors"] if i["lead"]) or "lead undisclosed"
        out += [
            (f"## {n}. Explaining this YC startup: {ep['company']['name']} ({dl['round']})" if ep.get("format") == "yc"
             else f"## {n}. {ep['company']['name']}: {terms}"),
            f"{ep['company']['what']} · {ep['company']['city']['name']} · led by {leads}",
            f"Source: [{ep['source']['name']}]({ep['source']['url']}) · {words} words (~{round(words / 2.8)}s)"
            + (f" · appeal {rv['appeal']}/10" if rv.get("appeal") else ""),
            "",
            *([f"> **On screen:** {ep['hookText']}"] if ep.get("hookText") else []),
            f"> **Hook:** {ep['scenes'][0]['narration']}",
            *[f"> **Hook {v['id']} ({v['angle']}):** {v['narration']}" for v in ep.get("hookVariants") or []],
            f"> **Take:** {ep['take']}",
            *([f"> **Question:** {ep['question']}"] if ep.get("question") else []),
            *([f"> **Your first comment:** {rv['first_comment']}"] if rv.get("first_comment") else []),
            "",
            "**Check:** " + "; ".join([f"amount per source: \"{rv['amount_evidence']}\""] + rv["facts_to_check"]),
            "",
            "<details><summary>Full script</summary>",
            "",
        ]
        out += [f"**{s['kind'].upper()}:** {s['narration']}  " for s in ep["scenes"]]
        out += ["", "</details>", ""]
    if ru:
        ep = ru["episode"]
        words = sum(len(s["narration"].split()) for s in ep["scenes"])
        from .roundup import nice
        out += [f"## {len(drafts) + 1}. {nice(ep.get('title') or 'The last 24 hours in VC')} ({len(ep['deals'])} deals, ~{round(words / 2.8)}s)", ""]
        out += [f"- {x['company']}: {x['amount']} {x['round']}" + (f", led by {x['lead']}" if x["lead"] else "")
                + f" ([{x['source']}]({x.get('url', '')}))" for x in ep["deals"]]
        out += ["", "**Check:** amounts per source: " + "; ".join(f"{k}: \"{v}\"" for k, v in ru["review"]["amount_evidence"].items()),
                "", "<details><summary>Full script</summary>", ""]
        out += [f"**{s['kind'].upper()}:** {s['narration']}  " for s in ep["scenes"]]
        out += ["", "</details>", ""]
    return "\n".join(out), mapping


def parse(comment: str) -> list[str] | None:
    """'approve 1 3' / 'approve 1,3' -> ['1', '3']; 'skip' -> []; anything else -> None.
    'remake 2' rebuilds a posted draft; 'force 2' posts a draft the check before posting held."""
    c = comment.strip().splitlines()[0].strip().lower() if comment.strip() else ""  # first line only: apps can append footers
    if re.match(r"^(skip|none|no)\b", c):
        return []
    m = re.match(r"^(?:approve|remake|force)\s+([\d,\s]+)$", c)
    if not m:
        return None
    return [x for x in re.split(r"[,\s]+", m[1]) if x]


def resolve(cfg, nums: list[str], day: str | None = None) -> list[str]:
    mapping = _mapping(cfg, day)
    missing = [n for n in nums if n not in mapping]
    if missing:
        raise SystemExit(f"No draft numbered {', '.join(missing)} in the {day or 'latest'} digest.")
    return [mapping[n] for n in nums]


def reject_rest(cfg, keep: list[str], day: str | None = None) -> None:
    for ep_id in _mapping(cfg, day).values():
        if ep_id.startswith("roundup:") and ep_id not in keep:
            from . import roundup
            d = roundup.load(cfg, ep_id.split(":", 1)[1])
            d["review"]["status"] = "rejected"
            roundup.save(cfg, d["episode"], d["review"])
            continue
        if ep_id not in keep:
            d = write.load_draft(cfg, ep_id)
            d["review"]["status"] = "rejected"
            write.save_draft(cfg, d["episode"], d["review"])
