"""What the pipeline spent, from data/costs.csv: one row per Claude call (write.log_cost) and one per ElevenLabs take
that missed the cache (tts.cached_speech, kind "voice", characters in output_tokens, $0 because the plan is monthly)."""
import csv
import os
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

HEADER = ["time", "workflow", "model", "effort", "kind", "purpose", "stop_reason", "input_tokens", "output_tokens",
          "cache_read_tokens", "usd"]


def log_path() -> Path:
    return Path(os.environ.get("CAPMAP_COST_LOG") or Path(__file__).resolve().parent.parent / "data" / "costs.csv")


def append(**row) -> None:
    """Add one row. Skipped when the data folder is missing (tests, a fresh checkout without capmap-data)."""
    path = log_path()
    if not path.parent.exists():
        return
    row.setdefault("time", datetime.now(timezone.utc).isoformat(timespec="seconds"))
    row.setdefault("workflow", os.environ.get("GITHUB_WORKFLOW", "local"))
    new = not path.exists()
    with path.open("a") as f:
        if new:
            f.write(",".join(HEADER) + "\n")
        f.write(",".join(str(row.get(k, "")).replace(",", " ") for k in HEADER) + "\n")


def rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open() as f:
        return list(csv.DictReader(f))


def report(path: Path, days: int = 7, today: datetime | None = None) -> str:
    """Markdown: today's spend, then the last `days` days by day, with calls that ran out of room counted."""
    today = (today or datetime.now(timezone.utc)).date()
    since = today - timedelta(days=days - 1)
    by_day, by_kind, wasted = defaultdict(float), defaultdict(float), defaultdict(float)
    voice_chars, refusals, schema_misses = 0, defaultdict(int), 0
    for r in rows(path):
        d = datetime.fromisoformat(r["time"]).date()
        if d < since:
            continue
        if r.get("kind") == "voice":
            voice_chars += int(r.get("output_tokens") or 0)
            continue
        if (r.get("stop_reason") or "").startswith("refusal"):
            refusals[r["stop_reason"]] += 1
        if (r.get("stop_reason") or "").startswith("schema_enforcement_failed"):
            schema_misses += 1
        usd = float(r.get("usd") or 0)
        by_day[d] += usd
        if d == today:
            by_kind[f"{r['workflow']} {r['kind']} ({r['model']}, {r['effort']})"] += usd
        if r.get("stop_reason") == "max_tokens":
            wasted[d] += usd
    if not by_day and not voice_chars:
        return "Claude spend: no calls logged yet."
    lines = [f"**Claude spend today:** ${by_day.get(today, 0):.2f}"]
    lines += [f"- {k}: ${v:.2f}" for k, v in sorted(by_kind.items(), key=lambda kv: -kv[1])]
    lines.append(f"\n**Last {days} days:** ${sum(by_day.values()):.2f}")
    for d in sorted(by_day):
        w = f" (${wasted[d]:.2f} on calls that ran out of room)" if wasted[d] else ""
        lines.append(f"- {d}: ${by_day[d]:.2f}{w}")
    if refusals:
        lines.append("\n**Declined by Claude:** " + ", ".join(f"{k} x{v}" for k, v in sorted(refusals.items())))
    if schema_misses:
        lines.append(f"\n**Answers that didn't match their schema (thrown away, sent again):** {schema_misses}")
    if voice_chars:
        lines.append(f"\n**ElevenLabs:** {voice_chars:,} new characters in {days} days (cached lines are free)")
    return "\n".join(lines)
