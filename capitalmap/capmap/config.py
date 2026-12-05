import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent.parent  # capitalmap/


class ConfigError(Exception):
    pass


def load(path: str | None = None) -> dict:
    load_dotenv(HERE / ".env")
    p = Path(path) if path else HERE / "config.yaml"
    if not p.exists():
        raise ConfigError(f"{p} not found. Copy config.example.yaml to config.yaml first.")
    cfg = yaml.safe_load(p.read_text()) or {}
    cfg["sources"] = yaml.safe_load((HERE / "sources.yaml").read_text())
    work = Path(cfg.get("work_dir", "./data"))
    cfg["work_dir"] = (work if work.is_absolute() else HERE / work).resolve()
    for sub in ("drafts", "episodes", "videos"):
        (cfg["work_dir"] / sub).mkdir(parents=True, exist_ok=True)
    vd = Path(cfg.get("render", {}).get("video_dir", "./video"))
    cfg.setdefault("render", {})["video_dir"] = (vd if vd.is_absolute() else HERE / vd).resolve()
    cfg.setdefault("posting", {})
    cfg["posting"]["api_url"] = os.getenv("POSTIZ_API_URL", "http://localhost:4007/api/public/v1").rstrip("/")
    cfg["posting"]["api_key"] = os.getenv("POSTIZ_API_KEY", "")
    # CI (GitHub Actions) sets channel ids and mode through the environment instead of config.yaml.
    for name, p in cfg["posting"].get("platforms", {}).items():
        if os.getenv(f"POSTIZ_{name.upper()}_ID"):
            p["integration_id"] = os.getenv(f"POSTIZ_{name.upper()}_ID")
    if os.getenv("POSTING_MODE"):
        cfg["posting"]["mode"] = os.getenv("POSTING_MODE")
    cfg["contact"] = os.getenv("CONTACT_EMAIL", "")
    return cfg


def user_agent(cfg: dict) -> str:
    c = cfg.get("contact")
    return f"CapitalMap/0.1 ({c})" if c else "CapitalMap/0.1"
