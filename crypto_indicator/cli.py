from __future__ import annotations

import argparse
import logging
import sys

from crypto_indicator.config import load
from crypto_indicator.notify import format_price
from crypto_indicator.sources import SOURCES, PriceClient


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cryptocurrency price ticker in the system tray.")
    parser.add_argument(
        "--source",
        choices=SOURCES,
        help="price source to start with (default: saved value or Binance Futures)",
    )
    parser.add_argument(
        "--symbol",
        help="symbol to start with, e.g. ethusdt (default: saved value or btcusdt)",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="print prices from every source and exit, without starting the tray",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="log every request and error")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )

    saved = load()
    source = args.source or saved.get("source") or SOURCES[0]
    if source not in SOURCES:
        source = SOURCES[0]
    symbol = (args.symbol or saved.get("symbol") or "btcusdt").lower()

    if args.once:
        return _print_prices(symbol)

    from crypto_indicator.tray import run

    try:
        run(source, symbol)
    except KeyboardInterrupt:
        pass
    return 0


def _print_prices(symbol: str) -> int:
    client = PriceClient()
    failed = False
    for source in SOURCES:
        price = client.fetch(source, symbol)
        if price is None:
            failed = True
            print(f"{source:<16} unavailable", file=sys.stderr)
        else:
            print(f"{source:<16} {symbol.upper():<10} {format_price(price)}")
    return 1 if failed else 0
