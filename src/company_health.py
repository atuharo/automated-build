"""個別銘柄の過去業績から、成長が健全に続いているかを判定する。

決算短信を毎回全部読む前の「一次チェック」として使うことを想定している。
最終的な投資判断は必ず短信本文・決算説明資料を確認した上で行うこと。
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from . import metrics


@dataclass
class YearlyFigures:
    fiscal_year_end: str
    sales: float | None
    operating_profit: float | None
    net_profit: float | None
    equity_ratio: float | None
    cfo: float | None
    roe: float | None


@dataclass
class CompanyHealthReport:
    code: str
    company_name: str
    years: list[YearlyFigures]
    sales_growth: list[float | None]
    op_growth: list[float | None]
    cfo_positive_all: bool
    cfo_positive_streak: int
    equity_ratio_trend: float | None
    verdict: str
    notes: list[str]


def _to_float(value) -> float | None:
    if value is None or value == "":
        return None
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    return None if pd.isna(v) else v


def extract_full_year_statements(fin_history: pd.DataFrame, max_years: int = 5) -> pd.DataFrame:
    """本決算(通期)の開示だけを抽出する。

    CurPerTypeの実際の文字列表記に依存せず、「対象期間の終了日 == 会計年度末日」
    という構造的な条件で本決算を判定する。修正報告等で同一会計年度が複数回
    開示されている場合は最新の開示のみを残す。
    """
    required = {"CurPerEn", "CurFYEn"}
    if fin_history.empty or not required.issubset(fin_history.columns):
        return pd.DataFrame()

    df = fin_history.copy()
    df["CurPerEn"] = pd.to_datetime(df["CurPerEn"], errors="coerce")
    df["CurFYEn"] = pd.to_datetime(df["CurFYEn"], errors="coerce")
    fy = df[df["CurPerEn"] == df["CurFYEn"]].dropna(subset=["CurFYEn"])
    if fy.empty:
        return fy
    fy = fy.sort_values(["CurFYEn", "DiscDate"]).groupby("CurFYEn", as_index=False).last()
    return fy.sort_values("CurFYEn").tail(max_years).reset_index(drop=True)


def build_report(
    code: str, fin_history: pd.DataFrame, company_name: str = "", max_years: int = 5
) -> CompanyHealthReport:
    fy = extract_full_year_statements(fin_history, max_years=max_years)

    if fy.empty:
        return CompanyHealthReport(
            code=code,
            company_name=company_name,
            years=[],
            sales_growth=[],
            op_growth=[],
            cfo_positive_all=False,
            cfo_positive_streak=0,
            equity_ratio_trend=None,
            verdict="判定不能 (本決算データなし)",
            notes=["fin_summaryから本決算の開示を検出できませんでした。"],
        )

    years = [
        YearlyFigures(
            fiscal_year_end=row["CurFYEn"].strftime("%Y-%m") if pd.notna(row["CurFYEn"]) else "",
            sales=_to_float(row.get("Sales")),
            operating_profit=_to_float(row.get("OP")),
            net_profit=_to_float(row.get("NP")),
            equity_ratio=metrics.normalize_ratio(_to_float(row.get("EqAR"))),
            cfo=_to_float(row.get("CFO")),
            roe=metrics.normalize_ratio(_to_float(row.get("ROE"))),
        )
        for _, row in fy.iterrows()
    ]

    sales_growth = [None] + [
        metrics.yoy_growth(years[i].sales, years[i - 1].sales) for i in range(1, len(years))
    ]
    op_growth = [None] + [
        metrics.yoy_growth(years[i].operating_profit, years[i - 1].operating_profit)
        for i in range(1, len(years))
    ]

    cfo_all_positive, cfo_streak = metrics.cfo_positive_streak([y.cfo for y in years])

    equity_ratios = [y.equity_ratio for y in years if y.equity_ratio is not None]
    equity_ratio_trend = (equity_ratios[-1] - equity_ratios[0]) if len(equity_ratios) >= 2 else None

    quality_years = [(y.cfo, y.net_profit) for y in years if y.cfo is not None and y.net_profit is not None]
    cfo_below_np_count = sum(1 for cfo, np_ in quality_years if cfo < np_)
    quality_concern = bool(quality_years) and cfo_below_np_count >= max(2, len(quality_years) - 1)

    notes: list[str] = []
    if quality_concern:
        notes.append(
            "営業CFが当期純利益を複数期にわたり下回っています。"
            "利益の質(在庫・売上債権の増加等)を短信のBS/CFで確認してください。"
        )
    if equity_ratio_trend is not None and equity_ratio_trend <= -0.10:
        notes.append(
            f"自己資本比率が過去{len(equity_ratios)}期で{equity_ratio_trend * 100:.1f}pt低下しています。"
            "財務レバレッジの上昇要因を確認してください。"
        )
    if not cfo_all_positive:
        notes.append(f"営業CFがプラスなのは直近{cfo_streak}期のみです。")

    positive_sales_years = [g for g in sales_growth[1:] if g is not None]
    positive_op_years = [g for g in op_growth[1:] if g is not None]
    sales_growth_ratio = (
        sum(1 for g in positive_sales_years if g > 0) / len(positive_sales_years)
        if positive_sales_years
        else None
    )
    op_growth_ratio = (
        sum(1 for g in positive_op_years if g > 0) / len(positive_op_years)
        if positive_op_years
        else None
    )
    latest_sales_growth = sales_growth[-1] if sales_growth else None
    latest_op_growth = op_growth[-1] if op_growth else None

    if sales_growth_ratio is None or op_growth_ratio is None:
        verdict = "判定不能 (比較可能な期間が不足)"
    elif (
        sales_growth_ratio >= 0.66
        and op_growth_ratio >= 0.66
        and cfo_all_positive
        and (latest_sales_growth or 0) > 0
        and (latest_op_growth or 0) > 0
    ):
        verdict = "順調に成長"
    elif (latest_sales_growth or 0) < 0 or (latest_op_growth or 0) < 0 or quality_concern:
        verdict = "要注意"
    else:
        verdict = "横ばい/一部に懸念"

    return CompanyHealthReport(
        code=code,
        company_name=company_name,
        years=years,
        sales_growth=sales_growth,
        op_growth=op_growth,
        cfo_positive_all=cfo_all_positive,
        cfo_positive_streak=cfo_streak,
        equity_ratio_trend=equity_ratio_trend,
        verdict=verdict,
        notes=notes,
    )


def _fmt_pct(v: float | None) -> str:
    return "―" if v is None else f"{v * 100:+.1f}%"


def _fmt_yen_oku(v: float | None) -> str:
    return "―" if v is None else f"{v / 1e8:,.0f}億円"


def format_report_text(report: CompanyHealthReport) -> str:
    header = f"*{report.company_name} ({report.code})* — 判定: *{report.verdict}*"
    if not report.years:
        return header + "\n" + "\n".join(report.notes)

    lines = [header, "", "決算期 | 売上高 | 営業増益率 | 純利益 | 自己資本比率 | 営業CF"]
    for i, y in enumerate(report.years):
        lines.append(
            f"{y.fiscal_year_end} | {_fmt_yen_oku(y.sales)} | {_fmt_pct(report.op_growth[i])} | "
            f"{_fmt_yen_oku(y.net_profit)} | "
            f"{'―' if y.equity_ratio is None else f'{y.equity_ratio * 100:.1f}%'} | "
            f"{_fmt_yen_oku(y.cfo)}"
        )

    if report.notes:
        lines.append("")
        lines.append("懸念点:")
        lines.extend(f"・{n}" for n in report.notes)

    return "\n".join(lines)
