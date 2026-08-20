"""Slack Incoming Webhook への通知。"""
from __future__ import annotations

import requests

from . import config


def send_slack_message(text: str, webhook_url: str | None = None) -> bool:
    """Slackにメッセージを送信する。webhook未設定時はコンソール出力のみでFalseを返す。"""
    url = webhook_url or config.get_slack_webhook_url()
    if not url:
        print("[notifier] SLACK_WEBHOOK_URL 未設定のため、コンソールに出力します:\n")
        print(text)
        return False

    resp = requests.post(url, json={"text": text}, timeout=10)
    resp.raise_for_status()
    return True
