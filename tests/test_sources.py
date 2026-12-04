import json
import threading
import time

import pytest
import requests

from crypto_indicator.sources import (
    SOURCE_BINANCE,
    SOURCE_BINANCE_FUTURES,
    SOURCE_BLOCKCHAIN,
    SOURCE_HUOBI,
    FuturesStream,
    PriceClient,
    parse_futures_ticker,
)


class FakeResponse:
    def __init__(self, payload, status=200):
        self.payload = payload
        self.status = status

    def raise_for_status(self):
        if self.status >= 400:
            raise requests.HTTPError(f"status {self.status}")

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, payload, status=200):
        self.payload = payload
        self.status = status
        self.headers = {}
        self.calls = []

    def get(self, url, timeout=None, **kwargs):
        self.calls.append((url, kwargs))
        return FakeResponse(self.payload, self.status)


def test_binance_uses_ticker_price():
    session = FakeSession({"symbol": "BTCUSDT", "price": "49493.08000000"})
    client = PriceClient(session=session)

    assert client.fetch(SOURCE_BINANCE, "btcusdt") == pytest.approx(49493.08)
    assert session.calls[0][0].endswith("/api/v3/ticker/price")
    assert session.calls[0][1]["params"] == {"symbol": "BTCUSDT"}


def test_binance_futures_reads_ticker_price():
    session = FakeSession({"symbol": "BTCUSDT", "price": "49493.08"})
    client = PriceClient(session=session)

    assert client.fetch(SOURCE_BINANCE_FUTURES, "btcusdt") == pytest.approx(49493.08)
    assert session.calls[0][0].endswith("/fapi/v1/ticker/price")


def test_huobi_reads_close():
    session = FakeSession({"status": "ok", "tick": {"close": 1555.84}})
    client = PriceClient(session=session)

    assert client.fetch(SOURCE_HUOBI, "ethusdt") == pytest.approx(1555.84)


def test_huobi_error_status_returns_none():
    session = FakeSession({"status": "error", "err-msg": "invalid symbol"})
    client = PriceClient(session=session)

    assert client.fetch(SOURCE_HUOBI, "kshusdt") is None


def test_blockchain_reads_usd_last():
    session = FakeSession({"USD": {"last": 49493.08}})
    client = PriceClient(session=session)

    assert client.fetch(SOURCE_BLOCKCHAIN, "btcusdt") == pytest.approx(49493.08)


def test_http_error_returns_none():
    session = FakeSession({}, status=500)
    client = PriceClient(session=session)

    assert client.fetch(SOURCE_BINANCE, "btcusdt") is None


def test_unknown_source_returns_none():
    client = PriceClient(session=FakeSession({}))

    assert client.fetch("Coinsbit", "btcusdt") is None


def test_parse_futures_ticker():
    message = json.dumps({"stream": "btcusdt@miniTicker", "data": {"c": "49493.08"}})

    assert parse_futures_ticker(message) == pytest.approx(49493.08)


def test_parse_futures_ticker_rejects_garbage():
    with pytest.raises(KeyError):
        parse_futures_ticker(json.dumps({"data": {}}))


def test_futures_message_updates_price_and_timestamp():
    prices = []
    stream = FuturesStream(prices.append)
    stream._last_message = 0.0

    stream._on_message(None, json.dumps({"data": {"c": "49493.08"}}))

    assert prices == [pytest.approx(49493.08)]
    assert stream._last_message > 0


def test_futures_message_ignores_garbage():
    prices = []
    stream = FuturesStream(prices.append)

    stream._on_message(None, json.dumps({"data": {}}))

    assert prices == []


def test_futures_open_resets_backoff():
    stream = FuturesStream(lambda _price: None, min_backoff=1.0, max_backoff=30.0)
    stream._backoff = 8.0

    stream._on_open(None)

    assert stream._backoff == 1.0


def test_futures_watchdog_polls_when_stream_is_silent():
    class FakeClient:
        def fetch(self, _source, _symbol):
            return 123.45

    prices = []
    stream = FuturesStream(
        prices.append,
        fallback_after=0.0,
        fallback_interval=0.01,
    )
    stream._last_message = 0.0
    stream._fallback_client = FakeClient()

    thread = threading.Thread(target=stream._watch, daemon=True)
    thread.start()
    deadline = time.monotonic() + 1.0
    while not prices and time.monotonic() < deadline:
        time.sleep(0.01)

    stream.stop()
    thread.join(timeout=1.0)

    assert prices
    assert prices[0] == pytest.approx(123.45)


def test_futures_stream_reconnects_and_backs_off(monkeypatch):
    attempts = []
    stream = FuturesStream(lambda _price: None, min_backoff=0.001, max_backoff=1.0)

    class FakeApp:
        def __init__(self, *_args, **_kwargs):
            pass

        def run_forever(self, **_kwargs):
            attempts.append(1)
            if len(attempts) >= 2:
                stream._stop.set()

    monkeypatch.setattr("crypto_indicator.sources.websocket.WebSocketApp", FakeApp)

    stream._run()

    assert len(attempts) == 2
    assert stream._backoff == pytest.approx(0.002)
