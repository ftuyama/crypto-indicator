"""System tray UI built on pystray.

The icon shows the selected coin's logo. The price is displayed in the macOS
menu bar title and as the tray tooltip on every platform.
"""

from __future__ import annotations

import logging
import threading

import pystray
from PIL import Image

from crypto_indicator import ICONS_DIR
from crypto_indicator.alerts import AlertEngine
from crypto_indicator.notify import format_price, handle_events
from crypto_indicator.sources import (
    SOURCE_BINANCE_FUTURES,
    SOURCE_BLOCKCHAIN,
    SOURCES,
    FuturesStream,
    PriceClient,
)

log = logging.getLogger(__name__)

COINS = ("btc", "eth", "link", "eos", "dock")
BTC_ONLY_SOURCES = (SOURCE_BINANCE_FUTURES, SOURCE_BLOCKCHAIN)
POLL_INTERVAL = 1.0


def to_symbol(coin: str) -> str:
    return f"{coin}usdt"


def coin_label(coin: str) -> str:
    return f"{coin.upper()}/USDT"


class TrayApp:
    def __init__(self, source: str, symbol: str):
        self.source = source
        self.symbol = symbol
        if source in BTC_ONLY_SOURCES:
            self.symbol = to_symbol("btc")
        self.price: float | None = None
        self.alerts = AlertEngine()
        self.client = PriceClient()

        self._stop = threading.Event()
        self._stream: FuturesStream | None = None
        self._poller: threading.Thread | None = None
        self._started = False

        self.icon = pystray.Icon(
            "crypto-indicator",
            self._icon_image(),
            "crypto-indicator",
            menu=self._build_menu(),
        )

    def run(self) -> None:
        self.icon.run(setup=self._setup)

    def _setup(self, icon: pystray.Icon) -> None:
        icon.visible = True
        self._started = True
        self._restart_workers()

    def _build_menu(self) -> pystray.Menu:
        source_items = [
            pystray.MenuItem(
                source,
                self._make_select_source(source),
                checked=self._make_checked_source(source),
                radio=True,
            )
            for source in SOURCES
        ]
        coin_items = [
            pystray.MenuItem(
                coin_label(coin),
                self._make_select_coin(coin),
                checked=self._make_checked_coin(coin),
                radio=True,
            )
            for coin in COINS
        ]
        return pystray.Menu(
            *source_items,
            pystray.Menu.SEPARATOR,
            *coin_items,
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", self._quit),
        )

    def _make_select_source(self, source: str):
        def action(icon, _item):
            self.select_source(source)

        return action

    def _make_checked_source(self, source: str):
        return lambda _item: self.source == source

    def _make_select_coin(self, coin: str):
        def action(icon, _item):
            self.select_coin(coin)

        return action

    def _make_checked_coin(self, coin: str):
        return lambda _item: self.symbol == to_symbol(coin)

    def select_source(self, source: str) -> None:
        if source == self.source:
            return
        self.source = source
        if source in BTC_ONLY_SOURCES:
            self.symbol = to_symbol("btc")
        self.price = None
        self._update_icon()
        self._update_label()
        self._restart_workers()
        self.icon.update_menu()

    def select_coin(self, coin: str) -> None:
        if self.source in BTC_ONLY_SOURCES:
            log.info("%s only tracks BTC; ignoring %s", self.source, coin)
            self.symbol = to_symbol("btc")
        else:
            self.symbol = to_symbol(coin)
        self.price = None
        self._update_icon()
        self._update_label()
        self._restart_workers()
        self.icon.update_menu()

    def _restart_workers(self) -> None:
        self._stop_workers()
        if not self._started:
            return

        self._stop = threading.Event()
        if self.source == SOURCE_BINANCE_FUTURES:
            self._stream = FuturesStream(self._on_price)
            self._stream.start()
        else:
            self._poller = threading.Thread(
                target=self._poll_loop,
                args=(self._stop,),
                name="price-poller",
                daemon=True,
            )
            self._poller.start()

    def _stop_workers(self) -> None:
        self._stop.set()
        if self._stream is not None:
            self._stream.stop()
            self._stream = None
        if self._poller is not None:
            self._poller.join(timeout=0.5)
            self._poller = None

    def _poll_loop(self, stop: threading.Event) -> None:
        while not stop.is_set():
            price = self.client.fetch(self.source, self.symbol)
            if price is not None and not stop.is_set():
                self._on_price(price)
            stop.wait(POLL_INTERVAL)

    def _on_price(self, price: float) -> None:
        self.price = price
        handle_events(self.alerts.evaluate(self.source, self.symbol, price))
        self._update_label()

    def _update_label(self) -> None:
        if self.price is None:
            text = ""
            title = "crypto-indicator"
        else:
            text = f" {format_price(self.price)}"
            title = f"{self.symbol.upper()} {format_price(self.price)}"

        self._set_native_label(text)
        self._set_tooltip(title)

    def _set_tooltip(self, title: str) -> None:
        _call_ui_thread(lambda: setattr(self.icon, "title", title))

    def _update_icon(self) -> None:
        self.icon.icon = self._icon_image()

    def _icon_image(self) -> Image.Image:
        if self.source == SOURCE_BINANCE_FUTURES:
            path = ICONS_DIR / "btcf.png"
        else:
            path = ICONS_DIR / f"{self.symbol[:-4]}.png"
            if not path.exists():
                path = ICONS_DIR / "btc.png"
        with Image.open(path) as image:
            return image.convert("RGBA")

    def _set_native_label(self, text: str) -> None:
        """Show the price next to the icon where the platform allows it.

        pystray only exposes a title, so macOS and AppIndicator get a label
        through their native APIs; Windows and plain Xorg show it in the tooltip.
        """
        status_item = getattr(self.icon, "_status_item", None)
        if status_item is not None:
            button = status_item.button()

            def set_title() -> None:
                try:
                    button.setTitle_(text)
                except Exception:  # private AppKit API, never worth crashing the app
                    log.debug("could not set menu bar title", exc_info=True)

            _call_ui_thread(set_title)
            return

        indicator = getattr(self.icon, "_appindicator", None)
        if indicator is not None:
            _call_ui_thread(lambda: indicator.set_label(text, ""))

    def _quit(self, icon, _item) -> None:
        self._stop_workers()
        icon.stop()


def _call_ui_thread(func) -> None:
    """Run a native UI call on the platform's UI thread."""
    try:
        from PyObjCTools import AppHelper
    except ImportError:
        pass
    else:
        AppHelper.callAfter(func)
        return

    try:
        from gi.repository import GLib
    except ImportError:
        func()
        return

    GLib.idle_add(func)


def run(source: str, symbol: str) -> None:
    TrayApp(source, symbol).run()
