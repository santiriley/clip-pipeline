import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

VALID_RIGHTS = {"campaign", "permission", "own"}


class ConfigError(Exception):
    pass


def load(path: str = "config.yaml") -> dict:
    load_dotenv()
    p = Path(path)
    if not p.exists():
        raise ConfigError(f"{path} not found. Copy config.example.yaml to config.yaml first.")
    cfg = yaml.safe_load(p.read_text()) or {}
    cfg["work_dir"] = Path(cfg.get("work_dir", "./data")).expanduser().resolve()
    for sub in ("raw", "clips", "logs"):
        (cfg["work_dir"] / sub).mkdir(parents=True, exist_ok=True)
    cfg.setdefault("posting", {})
    cfg["posting"]["api_url"] = os.getenv("POSTIZ_API_URL", "http://localhost:4007/api/public/v1").rstrip("/")
    cfg["posting"]["api_key"] = os.getenv("POSTIZ_API_KEY", "")
    return cfg


def check_source(src: dict) -> None:
    """Refuse to clip anything without a stated right to do so."""
    url = src.get("url", "")
    rights = src.get("rights")
    if not url or "REPLACE_ME" in url:
        raise ConfigError("Source has no real url.")
    if rights not in VALID_RIGHTS:
        raise ConfigError(
            f"{url}: rights must be one of {sorted(VALID_RIGHTS)}. "
            "Clipping without a campaign or permission gets accounts struck and earns nothing."
        )
    if rights == "campaign" and not src.get("campaign"):
        raise ConfigError(f"{url}: rights=campaign needs a campaign name.")
