"""One-line notes the daily and approve workflows copy onto the drafts issue.

`skipped()` logs `skipped: <reason>`. capmap-daily.yml comments those lines after it opens the issue, and
capmap-approve.yml includes them in the report it already posts with `gh issue comment`.
"""


def skipped(reason: str, log=print) -> str:
    line = "skipped: " + " ".join(str(reason).split())
    log(f"  {line}")
    return line
