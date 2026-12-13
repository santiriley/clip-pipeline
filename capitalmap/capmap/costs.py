"""What the pipeline spent on Claude, from data/costs.csv (one row per call, written by write.log_cost)."""
import csv
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path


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
    for r in rows(path):
        d = datetime.fromisoformat(r["time"]).date()
        if d < since:
            continue
        usd = float(r.get("usd") or 0)
        by_day[d] += usd
        if d == today:
            by_kind[f"{r['workflow']} {r['kind']} ({r['model']}, {r['effort']})"] += usd
        if r.get("stop_reason") == "max_tokens":
            wasted[d] += usd
    if not by_day:
        return "Claude spend: no calls logged yet."
    lines = [f"**Claude spend today:** ${by_day.get(today, 0):.2f}"]
    lines += [f"- {k}: ${v:.2f}" for k, v in sorted(by_kind.items(), key=lambda kv: -kv[1])]
    lines.append(f"\n**Last {days} days:** ${sum(by_day.values()):.2f}")
    for d in sorted(by_day):
        w = f" (${wasted[d]:.2f} on calls that ran out of room)" if wasted[d] else ""
        lines.append(f"- {d}: ${by_day[d]:.2f}{w}")
    return "\n".join(lines)
