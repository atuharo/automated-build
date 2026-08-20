#!/usr/bin/env python3
"""機械的スクリーニングを実行し、CSV出力とSlack通知を行う。

config/screening.yaml の条件で全上場銘柄(REIT含む)をスコアリングし、
min_pass_conditions個以上を満たす銘柄を data/screening_YYYYMMDD.csv に出力する。

全銘柄の株価・出来高・財務情報を取得するため数分〜十数分かかることがある。
"""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import config
from src.jquants_client import JQuantsData
from src.notifier import send_slack_message
from src.screening import format_screening_message, run_full_screening


def main() -> None:
    cfg = config.load_screening_config()
    data = JQuantsData()

    df = run_full_screening(cfg, data=data)

    config.DATA_DIR.mkdir(exist_ok=True)
    out_path = config.DATA_DIR / f"screening_{datetime.now():%Y%m%d}.csv"
    if not df.empty:
        df.drop(columns=["passed_conditions"]).assign(
            passed_conditions=df["passed_conditions"].apply(lambda xs: "|".join(xs))
        ).to_csv(out_path, index=False, encoding="utf-8-sig")
        print(f"[run_screening] CSV出力: {out_path}")

    message = format_screening_message(df)
    print(message)
    send_slack_message(message)


if __name__ == "__main__":
    main()
