import json

import pytest

from crypto_indicator import config


@pytest.fixture
def config_file(tmp_path, monkeypatch):
    path = tmp_path / "config.json"
    monkeypatch.setattr(config, "config_path", lambda: path)
    return path


def test_save_then_load_round_trips(config_file):
    config.save("Binance", "ethusdt")

    assert config.load() == {"source": "Binance", "symbol": "ethusdt"}


def test_load_returns_empty_when_missing(config_file):
    assert config.load() == {}


def test_load_ignores_invalid_json(config_file):
    config_file.write_text("not json", encoding="utf-8")

    assert config.load() == {}


def test_load_ignores_non_mapping(config_file):
    config_file.write_text(json.dumps([1, 2]), encoding="utf-8")

    assert config.load() == {}


def test_load_drops_unknown_and_non_string_fields(config_file):
    config_file.write_text(
        json.dumps({"source": "Huobi", "symbol": 1, "extra": "ignored"}),
        encoding="utf-8",
    )

    assert config.load() == {"source": "Huobi"}
