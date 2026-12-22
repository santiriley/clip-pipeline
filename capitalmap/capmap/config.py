import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent.parent  # capitalmap/
CHANNELS = HERE / "channels"

# The account this repo has always run. A run with no channel named (CAPMAP_CHANNEL unset) behaves exactly as before.
DEFAULT_CHANNEL = {"id": "capital-map", "name": "Capital Map", "language": "en", "env_prefix": "POSTIZ_"}


class ConfigError(Exception):
    pass


def _merge(base: dict, over: dict) -> dict:
    """base with over laid on top: nested dicts merge key by key, anything else in over replaces base's value."""
    out = dict(base)
    for k, v in (over or {}).items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def _channel(cfg: dict, cid: str, channels_dir: Path) -> tuple[dict, dict]:
    """(merged config, the channel file's own keys). A second channel shares the pipeline, never the accounts:
    Postiz ids it doesn't set itself are cleared, so a missing id skips that platform instead of posting to Capital Map."""
    cp = channels_dir / f"{cid}.yaml"
    if not cp.exists():
        raise ConfigError(f"Unknown channel '{cid}': {cp} not found.")
    over = yaml.safe_load(cp.read_text()) or {}
    own = (over.get("posting") or {}).get("platforms") or {}
    for name, p in ((cfg.get("posting") or {}).get("platforms") or {}).items():
        if isinstance(p, dict) and not (own.get(name) or {}).get("integration_id"):
            p["integration_id"] = ""
    merged = _merge(cfg, over)
    merged["channel"] = {**(over.get("channel") or {}), "id": cid}
    merged["channel"].setdefault("name", cid)
    merged["channel"].setdefault("env_prefix", f"POSTIZ_{cid.upper().replace('-', '_')}_")
    return merged, over


def load(path: str | None = None, channel: str | None = None, channels_dir: Path | None = None) -> dict:
    load_dotenv(HERE / ".env")
    p = Path(path) if path else HERE / "config.yaml"
    if not p.exists():
        raise ConfigError(f"{p} not found. Copy config.example.yaml to config.yaml first.")
    cfg = yaml.safe_load(p.read_text()) or {}
    cid = (channel if channel is not None else os.getenv("CAPMAP_CHANNEL", "")).strip()
    over: dict = {}
    if cid and cid != DEFAULT_CHANNEL["id"]:
        cfg, over = _channel(cfg, cid, channels_dir or CHANNELS)
    cfg["channel"] = {**DEFAULT_CHANNEL, **(cfg.get("channel") or {})}
    cfg["sources"] = yaml.safe_load((HERE / cfg.get("sources_file", "sources.yaml")).read_text())
    work = Path(cfg.get("work_dir", "./data"))
    if over and "work_dir" not in over:
        work = work / cfg["channel"]["id"]  # each extra channel keeps its own drafts, ledger and covered list
    cfg["work_dir"] = (work if work.is_absolute() else HERE / work).resolve()
    for sub in ("drafts", "episodes", "videos"):
        (cfg["work_dir"] / sub).mkdir(parents=True, exist_ok=True)
    vd = Path(cfg.get("render", {}).get("video_dir", "./video"))
    cfg.setdefault("render", {})["video_dir"] = (vd if vd.is_absolute() else HERE / vd).resolve()
    cfg.setdefault("posting", {})
    cfg["posting"]["api_url"] = os.getenv("POSTIZ_API_URL", "http://localhost:4007/api/public/v1").rstrip("/")
    cfg["posting"]["api_key"] = os.getenv("POSTIZ_API_KEY", "")
    # CI (GitHub Actions) sets channel ids and mode through the environment instead of config.yaml. Capital Map reads
    # POSTIZ_<PLATFORM>_ID; another channel reads its own prefix, e.g. POSTIZ_ES_WORLD_INSTAGRAM_ID.
    prefix = cfg["channel"]["env_prefix"]
    for name, p in cfg["posting"].get("platforms", {}).items():
        if os.getenv(f"{prefix}{name.upper()}_ID"):
            p["integration_id"] = os.getenv(f"{prefix}{name.upper()}_ID")
    if os.getenv("POSTING_MODE"):
        cfg["posting"]["mode"] = os.getenv("POSTING_MODE")
    cfg["contact"] = os.getenv("CONTACT_EMAIL", "")
    return cfg


def language(cfg: dict) -> str:
    return (cfg.get("channel") or {}).get("language", "en")


def user_agent(cfg: dict) -> str:
    c = cfg.get("contact")
    return f"CapitalMap/0.1 ({c})" if c else "CapitalMap/0.1"
