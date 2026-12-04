"""Price providers.

Each provider is queried with a lower-case concatenated symbol such as
``btcusdt``. ``Blockchain`` only trades BTC, so it ignores the symbol and
reports BTC/USD.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from collections.abc import Callable

import requests
import websocket

log = logging.getLogger(__name__)

SOURCE_BINANCE_FUTURES = "Binance Futures"
SOURCE_BINANCE = "Binance"
SOURCE_HUOBI = "Huobi"
SOURCE_BLOCKCHAIN = "Blockchain"

SOURCES = (
    SOURCE_BINANCE_FUTURES,
    SOURCE_BINANCE,
    SOURCE_HUOBI,
    SOURCE_BLOCKCHAIN,
)

FUTURES_URL = "wss://fstream.binance.com/stream?streams=btcusdt@miniTicker"


def parse_futures_ticker(message: str) -> float:
    """Return the close price from a Binance Futures miniTicker message."""
    return float(json.loads(message)["data"]["c"])


class PriceClient:
    """Fetches the current price from a spot exchange."""

    def __init__(
        self,
        session: requests.Session | None = None,
        timeout: float = 10.0,
        log_interval: float = 60.0,
    ):
        self.session = session or requests.Session()
        self.session.headers.setdefault("User-Agent", "crypto-indicator/2.0")
        self.timeout = timeout
        self.log_interval = log_interval
        self._last_failure_log: dict[tuple[str, str], float] = {}

    def fetch(self, source: str, symbol: str) -> float | None:
        try:
            if source == SOURCE_BINANCE:
                return self._binance(symbol)
            if source == SOURCE_BINANCE_FUTURES:
                return self._binance_futures(symbol)
            if source == SOURCE_HUOBI:
                return self._huobi(symbol)
            if source == SOURCE_BLOCKCHAIN:
                return self._blockchain()
            raise ValueError(f"unknown source: {source}")
        except (requests.RequestException, ValueError, KeyError, TypeError, IndexError) as exc:
            self._log_failure(source, symbol, exc)
            return None

    def _log_failure(self, source: str, symbol: str, exc: Exception) -> None:
        key = (source, symbol)
        now = time.monotonic()
        last = self._last_failure_log.get(key, float("-inf"))
        if now - last >= self.log_interval:
            self._last_failure_log[key] = now
            log.warning("%s price for %s failed: %s", source, symbol, exc)

    def _get(self, url: str, **kwargs) -> dict:
        response = self.session.get(url, timeout=self.timeout, **kwargs)
        response.raise_for_status()
        return response.json()

    def _binance(self, symbol: str) -> float:
        data = self._get(
            "https://api.binance.com/api/v3/ticker/price",
            params={"symbol": symbol.upper()},
        )
        return float(data["price"])

    def _binance_futures(self, symbol: str) -> float:
        data = self._get(
            "https://fapi.binance.com/fapi/v1/ticker/price",
            params={"symbol": symbol.upper()},
        )
        return float(data["price"])

    def _huobi(self, symbol: str) -> float:
        data = self._get(
            "https://api.huobi.pro/market/detail/merged",
            params={"symbol": symbol},
        )
        if data.get("status") != "ok":
            raise ValueError(f"huobi returned {data.get('err-msg', data.get('status'))}")
        return float(data["tick"]["close"])

    def _blockchain(self) -> float:
        data = self._get("https://blockchain.info/ticker")
        return float(data["USD"]["last"])


class FuturesStream:
    """Streams the BTC/USDT Binance Futures price over a websocket.

    Reconnects with exponential backoff until :meth:`stop` is called. Some
    networks (and Binance regions) accept the connection but send no data, so a
    watchdog falls back to polling the REST ticker whenever the stream has been
    silent for ``fallback_after`` seconds.
    """

    def __init__(
        self,
        on_price: Callable[[float], None],
        url: str = FUTURES_URL,
        min_backoff: float = 1.0,
        max_backoff: float = 30.0,
        fallback_after: float = 10.0,
        fallback_interval: float = 1.0,
    ):
        self.on_price = on_price
        self.url = url
        self.min_backoff = min_backoff
        self.max_backoff = max_backoff
        self.fallback_after = fallback_after
        self.fallback_interval = fallback_interval

        self._stop = threading.Event()
        self._ws: websocket.WebSocketApp | None = None
        self._thread: threading.Thread | None = None
        self._watchdog: threading.Thread | None = None
        self._backoff = min_backoff
        self._last_message = 0.0
        self._fallback_client: PriceClient | None = None

    def start(self) -> None:
        if self._thread is not None:
            return
        self._last_message = time.monotonic()
        self._thread = threading.Thread(target=self._run, name="futures-stream", daemon=True)
        self._watchdog = threading.Thread(
            target=self._watch, name="futures-watchdog", daemon=True
        )
        self._thread.start()
        self._watchdog.start()

    def stop(self) -> None:
        self._stop.set()
        if self._ws is not None:
            self._ws.close()
        for thread in (self._thread, self._watchdog):
            if thread is not None:
                thread.join(timeout=2)
        self._thread = None
        self._watchdog = None

    def _watch(self) -> None:
        """Poll the REST ticker while the websocket is silent."""
        while not self._stop.wait(self.fallback_interval):
            if time.monotonic() - self._last_message < self.fallback_after:
                continue
            if self._fallback_client is None:
                self._fallback_client = PriceClient()
            price = self._fallback_client.fetch(SOURCE_BINANCE_FUTURES, "btcusdt")
            if price is not None:
                self.on_price(price)

    def _run(self) -> None:
        while not self._stop.is_set():
            self._ws = websocket.WebSocketApp(
                self.url,
                on_message=self._on_message,
                on_error=self._on_error,
                on_open=self._on_open,
            )
            try:
                self._ws.run_forever(ping_interval=30, ping_timeout=10)
            except Exception as exc:  # websocket-client raises a variety of errors
                log.warning("futures websocket failed: %s", exc)
            if self._stop.wait(self._backoff):
                break
            self._backoff = min(self._backoff * 2, self.max_backoff)

    def _on_message(self, _ws, message: str) -> None:
        try:
            price = parse_futures_ticker(message)
        except (ValueError, KeyError, TypeError) as exc:
            log.warning("unexpected futures message: %s", exc)
            return
        self._last_message = time.monotonic()
        self.on_price(price)

    def _on_open(self, _ws) -> None:
        log.info("futures websocket connected")
        self._backoff = self.min_backoff

    def _on_error(self, _ws, error) -> None:
        log.warning("futures websocket error: %s", error)
