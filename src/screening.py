"""レイヤー2: 機械的スクリーニング。

config/screening.yaml の条件でユニバース(REIT含む全上場銘柄)をスコアリングする。
「全条件通過」ではなく min_pass_conditions 個以上を満たす銘柄を候補として残す。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

import pandas as pd

from . import metrics
from .company_health import _to_float, extract_full_year_statements
from .jquants_client import JQuantsData

CONDITION_LABELS = {
    "market_cap": "時価総額300〜3000億円",
    "op_growth": "営業増益+10%以上(前期比)",
    "forecast_growth": "通期(来期)予想も増益",
    "op_margin": "営業利益率が業種別基準以上",
    "equity_ratio": "自己資本比率が業種別基準以上",
    "cfo_positive": "営業CFが規定期数連続プラス",
    "per_below_sector_median": "PERが同業種(33業種)中央値以下",
    "volume": "直近20日平均出来高が基準以上",
}


def fetch_price_snapshot(data: JQuantsData) -> pd.DataFrame:
    """直近営業日の全銘柄終値を1回のAPI呼び出しで取得する。"""
    for offset in range(10):
        d = (datetime.now() - timedelta(days=offset)).strftime("%Y%m%d")
        df = data.client.get_eq_bars_daily(date_yyyymmdd=d)
        if not df.empty:
            return df
    return pd.DataFrame()


def fetch_volume_history(data: JQuantsData, window_days: int = 20) -> pd.DataFrame:
    """全銘柄の直近出来高履歴を取得し、銘柄ごとの平均出来高を計算する。"""
    end = datetime.now()
    start = end - timedelta(days=window_days * 3)  # 土日祝・休場日を考慮して余裕を持つ
    df = data.client.get_eq_bars_daily_range(start_dt=start, end_dt=end)
    if df.empty:
        return df
    vol_col = "AdjVo" if "AdjVo" in df.columns else "Vo"
    avg = (
        df.sort_values(["Code", "Date"])
        .groupby("Code")[vol_col]
        .apply(lambda s: metrics.average_volume(s.tolist(), window=window_days))
    )
    return avg.rename("avg_volume").reset_index()


def fetch_fin_snapshot(data: JQuantsData, lookback_days: int = 400) -> dict[str, pd.DataFrame]:
    """全銘柄の財務情報開示を取得し、銘柄コードごとの開示履歴にまとめる。

    lookback_daysはデフォルト400日(1年強)。決算期が3月以外の会社も
    直近の本決算を取りこぼさないための余裕。
    """
    end = datetime.now()
    start = end - timedelta(days=lookback_days)
    df = data.client.get_fin_summary_range(start_dt=start, end_dt=end)
    if df.empty:
        return {}
    return {str(code): g.reset_index(drop=True) for code, g in df.groupby("Code")}


@dataclass
class ScreeningResult:
    code: str
    company_name: str
    sector33: str
    sector_name: str
    market_cap: float | None
    op_growth: float | None
    forecast_op_growth: float | None
    op_margin: float | None
    equity_ratio: float | None
    cfo_positive_streak: int
    per: float | None
    avg_volume: float | None
    sector_per_median: float | None = None
    passed_conditions: list[str] = field(default_factory=list)
    score: int = 0


def evaluate_company(
    code: str,
    master_row: pd.Series,
    fin_history: pd.DataFrame,
    price: float | None,
    avg_volume: float | None,
) -> ScreeningResult | None:
    fy = extract_full_year_statements(fin_history, max_years=3)
    if fy.empty:
        return None
    latest_fy = fy.iloc[-1]
    prior_fy = fy.iloc[-2] if len(fy) >= 2 else None

    sales = _to_float(latest_fy.get("Sales"))
    op = _to_float(latest_fy.get("OP"))
    eps = _to_float(latest_fy.get("EPS"))
    equity_ratio = metrics.normalize_ratio(_to_float(latest_fy.get("EqAR")))
    shares_out = _to_float(latest_fy.get("ShOutFY")) or _to_float(latest_fy.get("AvgSh"))

    op_growth = metrics.yoy_growth(op, _to_float(prior_fy.get("OP"))) if prior_fy is not None else None
    op_margin = metrics.operating_margin(op, sales)
    mcap = metrics.market_cap(price, shares_out)
    per = metrics.per(price, eps)

    # 通期(来期)予想: 直近開示がFY本決算そのものならNxFOP(来期の初期予想)、
    # そうでなければFOP(進行期の会社予想)を使う
    latest_disclosure = fin_history.sort_values(["DiscDate", "DiscTime"]).iloc[-1]
    is_fy_disclosure = pd.to_datetime(
        latest_disclosure.get("CurPerEn"), errors="coerce"
    ) == pd.to_datetime(latest_disclosure.get("CurFYEn"), errors="coerce")
    forecast_field = "NxFOP" if is_fy_disclosure else "FOP"
    forecast_op = _to_float(latest_disclosure.get(forecast_field))
    forecast_op_growth = metrics.yoy_growth(forecast_op, op)

    cfo_history = [_to_float(row.get("CFO")) for _, row in fy.iterrows()]
    _, cfo_streak = metrics.cfo_positive_streak(cfo_history)

    return ScreeningResult(
        code=code,
        company_name=str(master_row.get("CoName", "")),
        sector33=str(master_row.get("S33", "")),
        sector_name=str(master_row.get("S33Nm", "")),
        market_cap=mcap,
        op_growth=op_growth,
        forecast_op_growth=forecast_op_growth,
        op_margin=op_margin,
        equity_ratio=equity_ratio,
        cfo_positive_streak=cfo_streak,
        per=per,
        avg_volume=avg_volume,
    )


def _score_result(result: ScreeningResult, cfg: dict) -> None:
    """resultにpassed_conditions/scoreを書き込む (in-place)。"""
    mc = cfg["market_cap"]
    prof = cfg["profitability"]
    bs = cfg["balance_sheet"]
    liq = cfg["liquidity"]

    op_margin_min = prof["op_margin_min_overrides"].get(result.sector33, prof["op_margin_min"])
    equity_ratio_min = bs["equity_ratio_min_overrides"].get(result.sector33, bs["equity_ratio_min"])

    checks = {
        "market_cap": (
            result.market_cap is not None and mc["min_yen"] <= result.market_cap <= mc["max_yen"]
        ),
        "op_growth": (
            result.op_growth is not None and result.op_growth >= prof["op_growth_yoy_min"]
        ),
        "forecast_growth": (
            not prof["forecast_must_be_growth"]
            or (result.forecast_op_growth is not None and result.forecast_op_growth > 0)
        ),
        "op_margin": (result.op_margin is not None and result.op_margin >= op_margin_min),
        "equity_ratio": (
            result.equity_ratio is not None and result.equity_ratio >= equity_ratio_min
        ),
        "cfo_positive": result.cfo_positive_streak >= bs["cfo_positive_years"],
        "per_below_sector_median": (
            result.per is not None
            and result.sector_per_median is not None
            and result.per <= result.sector_per_median
        ),
        "volume": (
            result.avg_volume is not None and result.avg_volume >= liq["avg_volume_min_shares"]
        ),
    }
    result.passed_conditions = [k for k, v in checks.items() if v]
    result.score = len(result.passed_conditions)


def run_full_screening(cfg: dict, data: JQuantsData | None = None) -> pd.DataFrame:
    data = data or JQuantsData()

    universe = data.get_universe(include_reits=cfg["universe"].get("include_reits", True))
    exclude = cfg["universe"].get("exclude_market_codes") or []
    if exclude:
        universe = universe[~universe["Mkt"].isin(exclude)]
    print(f"[screening] ユニバース {len(universe)} 銘柄 (REIT含む: {cfg['universe'].get('include_reits', True)})")

    price_df = fetch_price_snapshot(data)
    price_col = "AdjC" if "AdjC" in price_df.columns else "C"
    price_map = price_df.set_index("Code")[price_col].to_dict() if not price_df.empty else {}

    volume_df = fetch_volume_history(data, window_days=cfg["liquidity"]["avg_volume_window_days"])
    volume_map = volume_df.set_index("Code")["avg_volume"].to_dict() if not volume_df.empty else {}

    fin_map = fetch_fin_snapshot(data)
    print(f"[screening] 財務情報が取得できた銘柄 {len(fin_map)} 件")

    results: list[ScreeningResult] = []
    for _, row in universe.iterrows():
        code = str(row["Code"])
        fin_history = fin_map.get(code)
        if fin_history is None or fin_history.empty:
            continue
        result = evaluate_company(
            code=code,
            master_row=row,
            fin_history=fin_history,
            price=price_map.get(code),
            avg_volume=volume_map.get(code),
        )
        if result is not None:
            results.append(result)

    print(f"[screening] 本決算データが揃っていた銘柄 {len(results)} 件")
    if not results:
        return pd.DataFrame()

    df = pd.DataFrame([r.__dict__ for r in results])
    sector_median = df.dropna(subset=["per"]).groupby("sector33")["per"].median()
    df["sector_per_median"] = df["sector33"].map(sector_median)
    for i, result in enumerate(results):
        result.sector_per_median = df.at[i, "sector_per_median"]
        _score_result(result, cfg)

    df = pd.DataFrame([r.__dict__ for r in results])
    min_pass = cfg["scoring"]["min_pass_conditions"]
    df = df[df["score"] >= min_pass].sort_values("score", ascending=False).reset_index(drop=True)
    return df


def format_screening_message(df: pd.DataFrame, top_n: int = 20) -> str:
    if df.empty:
        return "スクリーニング条件を満たす銘柄はありませんでした。"

    lines = [f"*スクリーニング結果: {len(df)}銘柄が条件を満たしました (上位{min(top_n, len(df))}件を表示)*", ""]
    for _, row in df.head(top_n).iterrows():
        passed = "・".join(CONDITION_LABELS[c] for c in row["passed_conditions"])
        mcap_oku = "―" if row["market_cap"] is None else f"{row['market_cap'] / 1e8:,.0f}億円"
        op_growth = "―" if row["op_growth"] is None else f"{row['op_growth'] * 100:+.1f}%"
        lines.append(
            f"・*{row['company_name']}* ({row['code']}, {row['sector_name']}) "
            f"score={row['score']}/8 時価総額{mcap_oku} 営業増益{op_growth}\n"
            f"  該当: {passed}"
        )
    return "\n".join(lines)
