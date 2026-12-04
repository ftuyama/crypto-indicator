# Crypto Price Indicator

Shows a cryptocurrency price ticker in your system tray (macOS menu bar on
macOS, the notification area on Linux and Windows), with sound and desktop
notifications when the price moves sharply.

![Screenshot](assets/screenshot.png)

## Sources

- **Binance Futures** — live BTC/USDT WebSocket stream
- **Binance** — spot price
- **Huobi** — spot price
- **Blockchain** — BTC/USD reference price

Coinsbit and P2PB2B were removed: both APIs are gone. AE, HT, EGT and KSH were
delisted, so the menu now offers BTC, ETH, LINK, EOS and DOCK.

Binance Futures and Blockchain only quote BTC, so selecting them switches the
symbol back to BTC.

## Install

Requires Python 3.10 or newer.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
```

## Run

```sh
python -m crypto_indicator
# or
./start.py
```

Useful options:

```sh
python -m crypto_indicator --source Binance --symbol ethusdt
python -m crypto_indicator --once   # print all prices and exit, no tray
```

The selected source and coin are remembered between runs. Command-line flags
override the saved choice.

The tray menu also has **Pause alerts** (keeps updating the price without sounds
or notifications) and **Test alert**.

On Linux the tray icon needs a status notifier host. Install PyGObject and
AppIndicator (or AyatanaAppIndicator); pystray uses that backend when available,
including the price label. GNOME users also need the AppIndicator shell
extension. Sound uses `paplay`, `aplay` or `ffplay`; notifications use
`notify-send`. On macOS the built-in `afplay` and `osascript` are used, and the
price is displayed next to the icon in the menu bar. On Windows the price is in
the tooltip.

`run.sh` / `stop.sh` start and stop the app in the background on Linux and
macOS, using `crypto-indicator.pid` to track the process.

## Alerts

The alert thresholds are unchanged from the original app: a one-sample delta
triggers sounds and notifications, and a mark price compared every 30 samples
catches slower moves. Each symbol scales the threshold by its own factor
(BTC 0.2 %, DOCK 1 %, others 0.5 %). Repeated identical sounds or notifications
are suppressed for 5 seconds to avoid alert spam. Sound files live in
`crypto_indicator/assets/alerts/`.

## Development

```sh
pip install -e ".[dev]"
ruff check .
pytest
```

## License

MIT — see [LICENSE](LICENSE).
