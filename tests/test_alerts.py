import pytest

from crypto_indicator.alerts import AlertEngine, Notification, SoundAlert


def test_first_price_only_initialises_state():
    engine = AlertEngine()

    assert engine.evaluate("Binance", "btcusdt", 100.0) == []


def test_none_or_zero_price_is_ignored():
    engine = AlertEngine()

    assert engine.evaluate("Binance", "btcusdt", None) == []
    assert engine.evaluate("Binance", "btcusdt", 0) == []


def test_btc_small_rise_alerts():
    engine = AlertEngine()
    engine.evaluate("Binance", "btcusdt", 100.0)
    engine.evaluate("Binance", "btcusdt", 100.0)

    events = engine.evaluate("Binance", "btcusdt", 100.3)

    assert [event for event in events if isinstance(event, SoundAlert)] == [
        SoundAlert("good.wav"),
        SoundAlert("good.wav"),
    ]
    notifications = [event for event in events if isinstance(event, Notification)]
    assert notifications[0].symbol == "btcusdt"
    assert notifications[0].delta == pytest.approx(0.3)


def test_btc_large_rise_uses_stronger_sound():
    engine = AlertEngine()
    engine.evaluate("Binance", "btcusdt", 100.0)
    engine.evaluate("Binance", "btcusdt", 100.0)
    engine.evaluate("Binance", "btcusdt", 100.1)

    events = engine.evaluate("Binance", "btcusdt", 100.6)

    assert SoundAlert("great.mp3") in events


def test_alt_coin_has_wider_threshold():
    engine = AlertEngine()
    engine.evaluate("Binance", "dockusdt", 100.0)
    engine.evaluate("Binance", "dockusdt", 100.0)

    assert engine.evaluate("Binance", "dockusdt", 100.9) == []


def test_symbol_change_resets_state():
    engine = AlertEngine()
    engine.evaluate("Binance", "btcusdt", 100.0)
    engine.evaluate("Binance", "btcusdt", 101.0)

    assert engine.evaluate("Binance", "ethusdt", 101.5) == []
    assert engine.last_price is None
    assert engine.mark_price is None
    assert engine.timer == 0


def test_long_term_mark_price_triggers():
    engine = AlertEngine()
    engine.evaluate("Binance", "btcusdt", 100.0)
    engine.evaluate("Binance", "btcusdt", 100.0)

    events = []
    for _ in range(10):
        events = engine.evaluate("Binance", "btcusdt", 100.0)

    assert engine.mark_price == 100.0
    assert events == []

    events = engine.evaluate("Binance", "btcusdt", 101.0)

    assert SoundAlert("YES.mp3") in events
    assert any(isinstance(event, Notification) for event in events)
    assert engine.mark_price == 101.0


def test_mark_price_refreshes_every_thirty_samples():
    engine = AlertEngine()
    for _ in range(31):
        engine.evaluate("Binance", "ethusdt", 100.0)

    assert engine.mark_price == 100.0
    assert engine.timer == 1
