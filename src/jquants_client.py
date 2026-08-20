"""J-Quants API v2 クライアントの薄いラッパー。

公式クライアント (jquants-api-client, jquantsapi.ClientV2) を利用する。
実行時に取得したDataFrameの列名は生のV2フィールド名 (Code, CoName, OP, EqAR 等) のまま扱う。
列の意味は README の「J-Quants V2 フィールド対応表」を参照。
"""
from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
import jquantsapi

from . import config

# J-REIT (投資法人) を見分けるためのキーワード。
# J-QuantsのMkt(市場区分)一覧にはREIT専用コードが存在しないため、
# 会社名が必ず「投資法人」で終わるという実務上の慣習で判定する。
REIT_NAME_KEYWORD = "投資法人"


def build_client(api_key: str | None = None) -> jquantsapi.ClientV2:
    key = api_key or config.get_jquants_api_key()
    return jquantsapi.ClientV2(api_key=key)


class JQuantsData:
    """スクリーニング/個別銘柄チェックで使うデータ取得をまとめたクラス。"""

    def __init__(self, client: jquantsapi.ClientV2 | None = None):
        self.client = client or build_client()

    # ------------------------------------------------------------------
    # ユニバース (上場銘柄一覧)
    # ------------------------------------------------------------------
    def get_universe(self, include_reits: bool = True) -> pd.DataFrame:
        """上場銘柄一覧を取得する。CoNameに「投資法人」を含む行がREIT。"""
        df = self.client.get_list()
        if df.empty:
            return df
        if not include_reits:
            df = df[~df["CoName"].str.contains(REIT_NAME_KEYWORD, na=False)]
        return df.reset_index(drop=True)

    def is_reit(self, df: pd.DataFrame) -> pd.Series:
        return df["CoName"].str.contains(REIT_NAME_KEYWORD, na=False)

    # ------------------------------------------------------------------
    # 株価 (直近の終値・出来高)
    # ------------------------------------------------------------------
    def get_recent_bars(self, code: str, lookback_days: int = 40) -> pd.DataFrame:
        """直近N日分の日足を取得 (時価総額・平均出来高計算用)。"""
        end = datetime.now()
        start = end - timedelta(days=lookback_days * 2)  # 土日祝を考慮して余裕を持つ
        df = self.client.get_eq_bars_daily(
            code=code,
            from_yyyymmdd=start.strftime("%Y%m%d"),
            to_yyyymmdd=end.strftime("%Y%m%d"),
        )
        if df.empty:
            return df
        return df.sort_values("Date").tail(lookback_days).reset_index(drop=True)

    # ------------------------------------------------------------------
    # 財務情報
    # ------------------------------------------------------------------
    def get_fin_history(self, code: str) -> pd.DataFrame:
        """指定銘柄の開示済み財務情報を全期間取得し、開示日昇順で返す。"""
        df = self.client.get_fin_summary(code=code)
        if df.empty:
            return df
        return df.sort_values(["DiscDate", "DiscTime"]).reset_index(drop=True)

    def get_latest_full_year_statement(self, code: str) -> pd.Series | None:
        """直近の本決算(通期, CurPerType == 'FY')の開示行を返す。"""
        df = self.get_fin_history(code)
        if df.empty or "CurPerType" not in df.columns:
            return None
        fy = df[df["CurPerType"] == "FY"]
        if fy.empty:
            return None
        return fy.iloc[-1]

    def get_fin_summary_for_date(self, date_yyyymmdd: str) -> pd.DataFrame:
        """指定日に開示された全銘柄の財務情報 (スクリーニングのバッチ取得用)。"""
        return self.client.get_fin_summary(date_yyyymmdd=date_yyyymmdd)

    # ------------------------------------------------------------------
    # 決算発表予定日
    # ------------------------------------------------------------------
    def get_earnings_dates_by_scheduled_date(self, date_yyyymmdd: str) -> pd.DataFrame:
        """指定日を発表予定日としている銘柄一覧 (REIT含む全上場銘柄)。"""
        return self.client.get_fin_earnings_date(scheduled_date_yyyymmdd=date_yyyymmdd)

    def get_earnings_dates_upcoming(self, days_ahead: int = 7) -> pd.DataFrame:
        """今日から days_ahead 日先までの決算発表予定を集約して返す。"""
        today = datetime.now()
        frames = []
        for offset in range(days_ahead + 1):
            d = (today + timedelta(days=offset)).strftime("%Y%m%d")
            df = self.get_earnings_dates_by_scheduled_date(d)
            if not df.empty:
                frames.append(df)
        if not frames:
            return pd.DataFrame()
        return pd.concat(frames).drop_duplicates(subset=["Code", "SchDate"]).sort_values(
            ["SchDate", "Code"]
        ).reset_index(drop=True)
