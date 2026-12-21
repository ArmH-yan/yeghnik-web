"""Alerts. Telegram when YGH_TELEGRAM_BOT_TOKEN and YGH_TELEGRAM_CHAT_ID are set; always logged.

Email alerts wait for the provider decision (open question 7); `send_alert` is the single place to add them.
"""

import logging

import httpx

from .config import get_settings

log = logging.getLogger("yeghnik.alerts")
sent: list[str] = []  # last alerts, kept for tests and the dev console


def send_alert(text: str) -> None:
    sent.append(text)
    del sent[:-50]
    log.info("ALERT %s", text)
    s = get_settings()
    if not (s.telegram_bot_token and s.telegram_chat_id):
        return
    try:
        httpx.post(
            f"https://api.telegram.org/bot{s.telegram_bot_token}/sendMessage",
            json={"chat_id": s.telegram_chat_id, "text": text, "disable_web_page_preview": True},
            timeout=10,
        ).raise_for_status()
    except httpx.HTTPError as exc:  # an alert failing must never break the request that caused it
        log.warning("Telegram alert failed: %s", exc)
