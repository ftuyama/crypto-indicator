import json

import pytest
import requests

from crypto_indicator.sources import (
    SOURCE_BINANCE,
    SOURCE_BINANCE_FUTURES,
    SOURCE_BLOCKCHAIN,
    SOURCE_HUOBI,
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
