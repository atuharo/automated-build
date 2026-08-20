#!/usr/bin/env python3
"""決算発表日カレンダー通知。毎朝Windowsタスクスケジューラから実行する想定。

使い方:
    python scripts/run_earnings_calendar.py
    python scripts/run_earnings_calendar.py --days 3
    python scripts/run_earnings_calendar.py --all  # ウォッチリスト無視して全銘柄
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import config
from src.earnings_calendar import fetch_upcoming_earnings, format_earnings_message
from src.jquants_client import JQuantsData
from src.notifier import send_slack_message


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=None, help="何日先まで見るか")
    parser.add_argument(
        "--all", action="store_true", help="config/watchlist.yamlを無視して全上場銘柄を対象にする"
    )
    args = parser.parse_args()

    watchlist_cfg = config.load_watchlist_config()
    days_ahead = args.days or watchlist_cfg.get("earnings_lookahead_days", 7)
    watch_codes = None if args.all else (watchlist_cfg.get("codes") or None)

    data = JQuantsData()
    df = fetch_upcoming_earnings(data, days_ahead=days_ahead, watch_codes=watch_codes)
    message = format_earnings_message(df, days_ahead)
    print(message)
    send_slack_message(message)


if __name__ == "__main__":
    main()
