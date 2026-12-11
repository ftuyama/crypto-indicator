<div align="center">

<img src="crypto_indicator/icons/btc.png" alt="" width="64" height="64" />

<h1>Crypto Price Indicator</h1>

<p>
  <strong>Know where the market is without leaving what you're doing.</strong><br />
  A live price ticker in your menu bar or system tray — and a loud nudge when something actually moves.
</p>

<p>
  <a href="#-install-in-60-seconds"><b>▸ Install</b></a> ·
  <a href="#-what-it-does">What it does</a> ·
  <a href="#-sources">Sources</a> ·
  <a href="#-alerts">Alerts</a> ·
  <a href="#-options">Options</a>
</p>

<p>
  <a href="https://github.com/ftuyama/crypto-indicator/actions/workflows/ci.yml"><img src="https://github.com/ftuyama/crypto-indicator/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/macOS%20·%20Linux%20·%20Windows-tray-444?logo=apple&logoColor=white" alt="macOS, Linux and Windows" />
  <img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT License" />
</p>

<p>
  <img src="assets/readme-menubar.png" alt="Menu bar item with the BTC price and the open tray menu" width="820" />
  <br />
  <sub><i>The menu bar item and tray menu. Illustration of the running app.</i></sub>
</p>

</div>

---

## 🕳️ The daily tab tax

You're deep in work. You want to know one number. So you:

- Open the exchange tab you never closed (again).
- Wait for the chart to load, dismiss the cookie banner, find the pair.
- Forget what you were doing, then do it all again 40 minutes later.

And the one time it mattered — a 3% move while you were in a meeting — you found out hours too late.

**This app puts the number where you already look**, and taps you on the shoulder only when the move is worth knowing about.

## ✅ What it does

- **Lives in the tray** — menu bar on macOS, notification area on Linux and Windows.
- **Updates from a live feed** — Binance Futures streams BTC/USDT over WebSocket; the others poll spot prices.
- **Alerts on sharp moves** — sound plus a desktop notification, with per-coin thresholds.
- **Stays out of the way** — pause alerts while keeping the price updating, or fire a test alert to check your setup.
- **Remembers your choice** — source and coin survive restarts; flags override them any time.
- **Runs on demand** — `--once` prints every source and exits, no tray required.

## 📈 Sources

| Source | What it is |
|---|---|
| **Binance Futures** | Live BTC/USDT WebSocket stream |
| **Binance** | Spot price |
| **Huobi** | Spot price |
| **Blockchain** | BTC/USD reference price |

Coinsbit and P2PB2B were removed — both APIs are gone. AE, HT, EGT and KSH were delisted, so the menu now offers **BTC, ETH, LINK, EOS and DOCK**.

Binance Futures and Blockchain only quote BTC, so selecting them switches the symbol back to BTC.

## ⚡ Install in 60 seconds

Requires Python 3.10 or newer.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e .
```

Run it:

```sh
python -m crypto_indicator
# or
./start.py
```

<div align="center">
  <img src="assets/screenshot.png" alt="Ticker in the menu bar" />
  <br />
  <sub><i>Real menu bar capture: icon plus price, nothing else.</i></sub>
</div>

## 🎛️ Options

```sh
python -m crypto_indicator --source Binance --symbol ethusdt
python -m crypto_indicator --once   # print all prices and exit, no tray
```

```
$ python -m crypto_indicator --once
Binance Futures  BTCUSDT    $46,688
Binance          BTCUSDT    $46,707
Huobi            BTCUSDT    $46,702
Blockchain       BTCUSDT    $46,665
```

Command-line flags override the saved choice. The tray menu also has **Pause alerts** (keeps updating the price without sounds or notifications) and **Test alert**.

## 🔔 Alerts

- A **one-sample delta** triggers sound and notification; a mark price compared every **30 samples** catches slower moves.
- Each symbol scales the threshold by its own factor: **BTC 0.2%**, **DOCK 1%**, others **0.5%**.
- Repeated identical sounds or notifications are suppressed for **5 seconds** — no alert spam.
- Sound files live in `crypto_indicator/assets/alerts/`.

## 🖥️ Platform notes

**Linux** — the tray icon needs a status notifier host. Install PyGObject and AppIndicator (or AyatanaAppIndicator); pystray uses that backend when available, including the price label. GNOME users also need the AppIndicator shell extension. Sound uses `paplay`, `aplay` or `ffplay`; notifications use `notify-send`.

**macOS** — built-in `afplay` and `osascript`; the price is displayed next to the icon in the menu bar.

**Windows** — the price lives in the tooltip.

`run.sh` / `stop.sh` start and stop the app in the background on Linux and macOS, using `crypto-indicator.pid` to track the process.

## 🛠 Development

```sh
pip install -e ".[dev]"
ruff check .
pytest
```

## 📄 License

MIT — see [LICENSE](LICENSE).
