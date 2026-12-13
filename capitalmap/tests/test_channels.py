import pytest
import yaml

from capmap import config, lang

BASE = {
    "posting": {"platforms": {"instagram": {"integration_id": "capmap-ig"}, "tiktok": {"integration_id": ""}}},
}


@pytest.fixture
def setup(tmp_path, monkeypatch):
    for k in ("CAPMAP_CHANNEL", "POSTIZ_INSTAGRAM_ID", "POSTIZ_TIKTOK_ID", "POSTIZ_ES_WORLD_INSTAGRAM_ID",
              "POSTIZ_ES_WORLD_TIKTOK_ID", "POSTING_MODE"):
        monkeypatch.delenv(k, raising=False)
    cfg_path = tmp_path / "config.yaml"
    cfg_path.write_text(yaml.safe_dump({**BASE, "work_dir": str(tmp_path / "data")}))
    channels = tmp_path / "channels"
    channels.mkdir()
    (channels / "es-world.yaml").write_text(yaml.safe_dump({"channel": {"name": "Mundo", "language": "es"},
                                                            "gate": {"mode": "report"}}))
    return cfg_path, channels, tmp_path


def test_no_channel_is_capital_map_as_before(setup, monkeypatch):
    cfg_path, channels, tmp = setup
    monkeypatch.setenv("POSTIZ_INSTAGRAM_ID", "from-env")
    cfg = config.load(str(cfg_path), channels_dir=channels)
    assert cfg["channel"]["id"] == "capital-map"
    assert config.language(cfg) == "en"
    assert cfg["work_dir"] == (tmp / "data").resolve()
    assert cfg["posting"]["platforms"]["instagram"]["integration_id"] == "from-env"
    assert lang.writer_rules(cfg) == ""


def test_naming_capital_map_explicitly_changes_nothing(setup):
    cfg_path, channels, tmp = setup
    cfg = config.load(str(cfg_path), channel="capital-map", channels_dir=channels)
    assert cfg["work_dir"] == (tmp / "data").resolve()
    assert cfg["posting"]["platforms"]["instagram"]["integration_id"] == "capmap-ig"


def test_extra_channel_never_inherits_capital_map_accounts(setup, monkeypatch):
    cfg_path, channels, tmp = setup
    monkeypatch.setenv("POSTIZ_INSTAGRAM_ID", "capital-map-ig")  # Capital Map's id stays Capital Map's
    cfg = config.load(str(cfg_path), channel="es-world", channels_dir=channels)
    assert cfg["channel"]["id"] == "es-world"
    assert cfg["channel"]["env_prefix"] == "POSTIZ_ES_WORLD_"
    assert cfg["posting"]["platforms"]["instagram"]["integration_id"] == ""
    assert cfg["work_dir"] == (tmp / "data" / "es-world").resolve()
    assert cfg["gate"]["mode"] == "report"


def test_extra_channel_reads_its_own_ids(setup, monkeypatch):
    cfg_path, channels, _ = setup
    monkeypatch.setenv("POSTIZ_ES_WORLD_INSTAGRAM_ID", "es-ig")
    monkeypatch.setenv("CAPMAP_CHANNEL", "es-world")
    cfg = config.load(str(cfg_path), channels_dir=channels)
    assert cfg["posting"]["platforms"]["instagram"]["integration_id"] == "es-ig"
    assert cfg["posting"]["platforms"]["tiktok"]["integration_id"] == ""


def test_spanish_channel_gets_spanish_writer_rules(setup):
    cfg_path, channels, _ = setup
    cfg = config.load(str(cfg_path), channel="es-world", channels_dir=channels)
    rules = lang.writer_rules(cfg)
    assert "mil millones" in rules and "vosotros" in rules


def test_spanish_rules_reach_the_writer_prompt_and_english_stays_unchanged(monkeypatch, tmp_path):
    from types import SimpleNamespace
    from capmap import write
    seen = []

    def parse(**kw):
        seen.append(kw)
        raise RuntimeError("stop")  # the writer call: only its prompt matters here

    monkeypatch.setattr(write, "article_text", lambda cfg, url: "x" * 3000)
    monkeypatch.setattr(write, "corroborate", lambda *a, **k: [])
    monkeypatch.setattr(write, "_client", lambda: SimpleNamespace(messages=SimpleNamespace(parse=parse)))
    item = {"title": "Brasil sube tasas", "url": "u", "source": "s", "summary": "", "published": "2026-12-13",
            "paywall": "none", "company": ""}
    crew = {"researcher": False, "reviewer": False}
    for channel, spanish in [({"language": "es"}, True), ({}, False)]:
        seen.clear()
        cfg = {"work_dir": tmp_path, "crew": crew, "channel": channel}
        assert write.write_one(cfg, dict(item), lambda *a: None) is None
        assert ("mil millones" in seen[-1]["system"]) is spanish


def test_unknown_channel_is_an_error(setup):
    cfg_path, channels, _ = setup
    with pytest.raises(config.ConfigError):
        config.load(str(cfg_path), channel="nope", channels_dir=channels)


def test_merge_is_deep():
    assert config._merge({"a": {"b": 1, "c": 2}, "d": 1}, {"a": {"c": 3}, "e": 4}) == {"a": {"b": 1, "c": 3}, "d": 1, "e": 4}
