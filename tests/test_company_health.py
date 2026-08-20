import pandas as pd

from src.company_health import build_report, extract_full_year_statements


def _fy_row(year: int, sales, op, np_, eqar, cfo):
    fy_end = f"{year}-03-31"
    return {
        "DiscDate": f"{year}-05-10",
        "DiscTime": "15:00",
        "Code": "99990",
        "CurPerSt": f"{year - 1}-04-01",
        "CurPerEn": fy_end,
        "CurFYSt": f"{year - 1}-04-01",
        "CurFYEn": fy_end,
        "Sales": sales,
        "OP": op,
        "NP": np_,
        "EqAR": eqar,
        "CFO": cfo,
        "ROE": 10.0,
    }


def _make_history(rows):
    return pd.DataFrame(rows)


def test_extract_full_year_statements_filters_by_period_equality():
    rows = [
        _fy_row(2022, 1000, 100, 70, 45.0, 90),
        # 四半期開示 (CurPerEn != CurFYEn) は除外されるはず
        {
            "DiscDate": "2022-08-10",
            "DiscTime": "15:00",
            "Code": "99990",
            "CurPerSt": "2022-04-01",
            "CurPerEn": "2022-06-30",
            "CurFYSt": "2022-04-01",
            "CurFYEn": "2023-03-31",
            "Sales": 300,
            "OP": 30,
            "NP": 20,
            "EqAR": 46.0,
            "CFO": 25,
            "ROE": 10.0,
        },
        _fy_row(2023, 1100, 115, 80, 46.0, 100),
    ]
    fy = extract_full_year_statements(_make_history(rows))
    assert len(fy) == 2
    assert list(fy["Sales"]) == [1000, 1100]


def test_build_report_growing_company_is_healthy():
    rows = [
        _fy_row(2020, 800, 60, 40, 42.0, 55),
        _fy_row(2021, 900, 75, 50, 43.0, 70),
        _fy_row(2022, 1000, 90, 60, 44.0, 85),
        _fy_row(2023, 1150, 110, 75, 45.0, 100),
    ]
    report = build_report("99990", _make_history(rows), company_name="テスト成長株")

    assert report.verdict == "順調に成長"
    assert report.cfo_positive_all is True
    assert all(g is None or g > 0 for g in report.sales_growth)
    assert all(g is None or g > 0 for g in report.op_growth)


def test_build_report_flags_cfo_below_net_profit():
    rows = [
        _fy_row(2020, 800, 60, 40, 42.0, 20),
        _fy_row(2021, 900, 40, 50, 40.0, 10),
        _fy_row(2022, 950, 20, 55, 38.0, 5),
    ]
    report = build_report("99990", _make_history(rows), company_name="テスト要注意株")

    assert report.verdict == "要注意"
    assert any("営業CF" in n for n in report.notes)


def test_build_report_handles_no_data():
    report = build_report("00000", pd.DataFrame(), company_name="データなし")
    assert report.verdict.startswith("判定不能")
