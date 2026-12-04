"""Desktop notifications and alarm sounds using native OS commands.

Deliberately dependency-free: playsound and the GTK/Notify bindings it replaced
were the most fragile part of the old app.
"""

from __future__ import annotations

import logging
import shutil
import subprocess
import sys
import time

from crypto_indicator import ASSETS_DIR
from crypto_indicator.alerts import AlertEvent, Notification, SoundAlert

log = logging.getLogger(__name__)

ALERTS_DIR = ASSETS_DIR / "alerts"


def format_price(price: float) -> str:
    if price >= 100:
        return f"${price:,.0f}"
    if price >= 1:
        return f"${price:,.2f}"
    return f"${price:.6f}".rstrip("0").rstrip(".")


def handle_events(events: list[AlertEvent]) -> None:
    for event in events:
        if isinstance(event, SoundAlert):
            play_sound(event.sound)
        elif isinstance(event, Notification):
            title = f"{event.symbol.upper()} {format_price(event.price)}"
            body = f"{event.delta:,.2f} % on {time.strftime('%Y-%m-%d %H:%M:%S')}"
            send_notification(title, body)


def play_sound(name: str) -> None:
    path = ALERTS_DIR / name
    if not path.exists():
        log.warning("sound file missing: %s", path)
        return

    if sys.platform == "darwin":
        command = ["afplay", str(path)]
    elif sys.platform == "win32":
        _play_sound_windows(path)
        return
    elif shutil.which("paplay"):
        command = ["paplay", str(path)]
    elif shutil.which("aplay"):
        command = ["aplay", "-q", str(path)]
    elif shutil.which("ffplay"):
        command = ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet", str(path)]
    else:
        log.warning("no audio player found (tried paplay, aplay, ffplay)")
        return

    _spawn(command)


def send_notification(title: str, body: str) -> None:
    if sys.platform == "darwin":
        script = (
            f'display notification "{_escape(body)}" with title "{_escape(title)}"'
        )
        _spawn(["osascript", "-e", script])
    elif sys.platform == "win32":
        log.info("%s: %s", title, body)
    elif shutil.which("notify-send"):
        _spawn(["notify-send", title, body])
    else:
        log.warning("notify-send not found; dropping notification: %s: %s", title, body)


def _play_sound_windows(path) -> None:
    import winsound

    winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)


def _spawn(command: list[str]) -> None:
    try:
        subprocess.Popen(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError as exc:
        log.warning("could not run %s: %s", command[0], exc)


def _escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')
