import csv
from datetime import datetime
from pathlib import Path

FIELDS = ["logged_at", "source_url", "rights", "campaign", "clip_file", "postiz_post_ids", "scheduled_for", "mode", "status"]


def path(work_dir: Path) -> Path:
    return work_dir / "ledger.csv"


def append(work_dir: Path, row: dict) -> None:
    p = path(work_dir)
    new = not p.exists()
    with p.open("a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow({"logged_at": datetime.now().isoformat(timespec="seconds"), **row})


def rows(work_dir: Path) -> list[dict]:
    p = path(work_dir)
    if not p.exists():
        return []
    with p.open() as f:
        return list(csv.DictReader(f))


def taken_slots(work_dir: Path) -> set[str]:
    return {r["scheduled_for"] for r in rows(work_dir) if r.get("scheduled_for")}


def already_posted(work_dir: Path, clip_file: str) -> bool:
    return any(r["clip_file"] == clip_file and r["status"] == "sent" for r in rows(work_dir))
