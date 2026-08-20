"""決算発表予定日カレンダー (レイヤー1: 一番最初に動かす「決算を見逃さない」ための機能)。"""
from __future__ import annotations

import pandas as pd

from .jquants_client import JQuantsData


def normalize_code(code: str) -> str:
    """4桁コードを5桁 (末尾0埋め) に正規化する。J-Quantsは5桁コードが基本。"""
    code = str(code).strip()
    return code if len(code) != 4 else code + "0"


def fetch_upcoming_earnings(
    data: JQuantsData, days_ahead: int = 7, watch_codes: list[str] | None = None
) -> pd.DataFrame:
    df = data.get_earnings_dates_upcoming(days_ahead=days_ahead)
    if df.empty:
        return df
    if watch_codes:
        normalized = {normalize_code(c) for c in watch_codes}
        df = df[df["Code"].astype(str).isin(normalized)]
    return df.reset_index(drop=True)


def format_earnings_message(df: pd.DataFrame, days_ahead: int) -> str:
    if df.empty:
        return f"今日から{days_ahead}日以内の決算発表予定はありません。"

    lines = [f"*決算発表予定 (今日から{days_ahead}日以内, {len(df)}件)*"]
    for sch_date, group in df.groupby("SchDate"):
        date_str = pd.to_datetime(sch_date).strftime("%m/%d")
        lines.append(f"\n*{date_str}*")
        for _, row in group.iterrows():
            fq = row.get("FQName", "")
            lines.append(f"・{row['CoName']} ({row['Code']}) {fq}")
    return "\n".join(lines)
