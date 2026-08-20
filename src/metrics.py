"""スクリーニング・銘柄チェックで使う指標計算 (すべて純粋関数、API非依存でテスト可能)。"""
from __future__ import annotations

import math

import pandas as pd


def normalize_ratio(value: float | None) -> float | None:
    """自己資本比率等が 45.2 (%表記) で来ても 0.452 (小数表記) で来ても 0.452 に揃える。"""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return value / 100 if abs(value) > 1.5 else value


def market_cap(price: float | None, shares_outstanding: float | None) -> float | None:
    if price is None or shares_outstanding is None:
        return None
    if math.isnan(price) or math.isnan(shares_outstanding):
        return None
    return price * shares_outstanding


def yoy_growth(current: float | None, previous: float | None) -> float | None:
    """前期比伸び率。previous が 0 以下(赤字転換・黒字転換絡み)のときは None を返す。"""
    if current is None or previous is None:
        return None
    if any(isinstance(v, float) and math.isnan(v) for v in (current, previous)):
        return None
    if previous == 0:
        return None
    return (current - previous) / abs(previous)


def operating_margin(operating_profit: float | None, sales: float | None) -> float | None:
    if operating_profit is None or sales in (None, 0):
        return None
    if math.isnan(operating_profit) or math.isnan(sales):
        return None
    return operating_profit / sales


def per(price: float | None, eps: float | None) -> float | None:
    if price is None or eps is None:
        return None
    if math.isnan(price) or math.isnan(eps) or eps <= 0:
        return None
    return price / eps


def average_volume(volumes: list[float], window: int = 20) -> float | None:
    values = [v for v in volumes[-window:] if v is not None and not math.isnan(v)]
    if not values:
        return None
    return sum(values) / len(values)


def progress_rate(cumulative_actual: float | None, forecast_full_year: float | None) -> float | None:
    """通期予想に対する累計実績の進捗率 (0.25 = 25%)。"""
    if cumulative_actual is None or forecast_full_year in (None, 0):
        return None
    if math.isnan(cumulative_actual) or math.isnan(forecast_full_year):
        return None
    return cumulative_actual / forecast_full_year


def progress_rate_delta_vs_prior_year(
    current_progress: float | None, prior_year_same_quarter_progress: float | None
) -> float | None:
    """今期の進捗率 - 前年同期の進捗率。プラスなら実質的に加速、マイナスなら減速。

    単純な「1Qで40%だから良い」ではなく、去年の同時期の進捗率との差分で
    季節性を除去した加速/減速判定をするための値。
    """
    if current_progress is None or prior_year_same_quarter_progress is None:
        return None
    return current_progress - prior_year_same_quarter_progress


def cfo_positive_streak(cfo_values: list[float | None]) -> tuple[bool, int]:
    """直近から遡って営業CFが連続でプラスの期数を返す。(全部プラスか, 連続プラス期数)"""
    streak = 0
    for v in reversed(cfo_values):
        if v is None or (isinstance(v, float) and math.isnan(v)) or v <= 0:
            break
        streak += 1
    return streak == len(cfo_values) and len(cfo_values) > 0, streak


def sector_median_per(df: pd.DataFrame, sector_col: str, per_col: str) -> pd.Series:
    """業種コードごとのPER中央値を返す (df自体のper_col列は事前に計算しておくこと)。"""
    return df.groupby(sector_col)[per_col].median()
