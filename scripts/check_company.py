#!/usr/bin/env python3
"""気になる個別銘柄の過去業績をチェックし、成長が健全に続いているか判定する。

使い方:
    python scripts/check_company.py 7203          # トヨタ自動車
    python scripts/check_company.py 7203 6758 8951 # 複数銘柄まとめて (最後はJ-REIT例)
    python scripts/check_company.py 7203 --notify  # Slackにも送る
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.company_health import build_report, format_report_text
from src.earnings_calendar import normalize_code
from src.jquants_client import JQuantsData
from src.notifier import send_slack_message


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("codes", nargs="+", help="銘柄コード (4桁 or 5桁)")
    parser.add_argument("--years", type=int, default=5, help="遡る本決算の期数 (デフォルト5期)")
    parser.add_argument("--notify", action="store_true", help="結果をSlackにも送信する")
    args = parser.parse_args()

    data = JQuantsData()
    messages = []
    for raw_code in args.codes:
        code = normalize_code(raw_code)
        fin_history = data.get_fin_history(code)
        company_name = ""
        if not fin_history.empty and "Code" in fin_history.columns:
            master = data.client.get_eq_master(code=code)
            if not master.empty and "CoName" in master.columns:
                company_name = master.iloc[0]["CoName"]

        report = build_report(code, fin_history, company_name=company_name, max_years=args.years)
        text = format_report_text(report)
        print(text)
        print()
        messages.append(text)

    if args.notify and messages:
        send_slack_message("\n\n---\n\n".join(messages))


if __name__ == "__main__":
    main()
