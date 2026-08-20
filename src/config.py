"""環境変数(.env)とYAML設定の読み込み。"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT_DIR / "config"
DATA_DIR = ROOT_DIR / "data"

load_dotenv(ROOT_DIR / ".env")


def _load_yaml(name: str) -> dict[str, Any]:
    path = CONFIG_DIR / name
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def load_screening_config() -> dict[str, Any]:
    return _load_yaml("screening.yaml")


def load_watchlist_config() -> dict[str, Any]:
    return _load_yaml("watchlist.yaml")


def get_jquants_api_key() -> str:
    key = os.environ.get("JQUANTS_API_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "JQUANTS_API_KEY が設定されていません。.env に設定してください "
            "(.env.example を .env にコピーして値を入れる)。"
        )
    return key


def get_slack_webhook_url() -> str | None:
    url = os.environ.get("SLACK_WEBHOOK_URL", "").strip()
    return url or None
