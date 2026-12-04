"""Price movement alerts.

The thresholds are carried over from the original app: a fast alert compares
consecutive prices, and a slower alert compares against a mark price refreshed
every 30 samples. ``btcusdt`` moves the least and ``dockusdt`` the most, so each
symbol scales its thresholds by its own gain factor.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class SoundAlert:
    sound: str


@dataclass(frozen=True)
class Notification:
    symbol: str
    delta: float
    price: float


AlertEvent = SoundAlert | Notification


def symbol_gain(symbol: str) -> float:
    if symbol == "btcusdt":
        return 0.2
    if symbol == "dockusdt":
        return 1.0
    return 0.5


class AlertEngine:
    """Turns a stream of prices into sound and notification events."""

    def __init__(
        self,
        cooldown: float = 5.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.cooldown = cooldown
        self.clock = clock
        self.timer = 0
        self.mark_price: float | None = None
        self.last_price: float | None = None
        self.last_symbol: str | None = None
        self.last_source: str | None = None
        self._last_event: dict[tuple[str, str], float] = {}

    def evaluate(self, source: str, symbol: str, price: float | None) -> list[AlertEvent]:
        if price is None or price <= 0:
            return []

        if symbol != self.last_symbol or source != self.last_source:
            self.last_symbol = symbol
            self.last_source = source
            self.mark_price = None
            self.last_price = None
            self.timer = 0
            self._last_event.clear()
            return []

        events = self._check_short_term(symbol, price)
        events += self._check_long_term(symbol, price)
        return [event for event in events if self._allow(symbol, event)]

    def _allow(self, symbol: str, event: AlertEvent) -> bool:
        """Drop repeated identical events within the cooldown window."""
        kind = event.sound if isinstance(event, SoundAlert) else "notification"
        key = (symbol, kind)
        now = self.clock()
        last = self._last_event.get(key)
        if last is not None and now - last < self.cooldown:
            return False
        self._last_event[key] = now
        return True

    def _check_short_term(self, symbol: str, price: float) -> list[AlertEvent]:
        if self.last_price is None:
            self.last_price = price
            return []

        delta = 100.0 * (price - self.last_price) / self.last_price
        gain = symbol_gain(symbol)
        self.last_price = price
        events: list[AlertEvent] = []

        if symbol == "btcusdt":
            if delta > 2 * gain:
                events.append(SoundAlert("great.wav"))
            elif delta > gain:
                events.append(SoundAlert("good.wav"))
            elif delta < -2 * gain:
                events.append(SoundAlert("wrong.wav"))
            elif delta < -gain:
                events.append(SoundAlert("beep.wav"))

        if delta > gain or delta < -gain:
            events.append(Notification(symbol, delta, price))
        return events

    def _check_long_term(self, symbol: str, price: float) -> list[AlertEvent]:
        self.timer += 1
        if self.timer % 30 == 0:
            self.mark_price = price
            self.timer = 1

        if self.mark_price is None:
            self.mark_price = price
            return []

        delta = 100.0 * (price - self.mark_price) / self.mark_price
        gain = symbol_gain(symbol)

        if delta > 3 * gain:
            sound = "YES.wav"
        elif delta > 2 * gain:
            sound = "great.wav"
        elif delta > gain:
            sound = "good.wav"
        elif delta < -3 * gain:
            sound = "nuclear.wav"
        elif delta < -2 * gain:
            sound = "alert.wav"
        elif delta < -gain:
            sound = "beep.wav"
        else:
            return []

        self.mark_price = price
        return [SoundAlert(sound), Notification(symbol, delta, price)]
