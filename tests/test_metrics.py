import math

from src import metrics


def test_normalize_ratio_handles_percent_and_fraction():
    assert metrics.normalize_ratio(45.2) == 0.452
    assert metrics.normalize_ratio(0.452) == 0.452
    assert metrics.normalize_ratio(None) is None
    assert metrics.normalize_ratio(float("nan")) is None


def test_market_cap():
    assert metrics.market_cap(1000, 1_000_000) == 1_000_000_000
    assert metrics.market_cap(None, 100) is None


def test_yoy_growth():
    assert metrics.yoy_growth(110, 100) == 0.1
    assert math.isclose(metrics.yoy_growth(90, 100), -0.1)
    assert metrics.yoy_growth(100, 0) is None
    assert metrics.yoy_growth(None, 100) is None


def test_operating_margin():
    assert metrics.operating_margin(50, 1000) == 0.05
    assert metrics.operating_margin(50, 0) is None


def test_per():
    assert metrics.per(1500, 100) == 15
    assert metrics.per(1500, 0) is None
    assert metrics.per(1500, -10) is None


def test_average_volume():
    assert metrics.average_volume([10, 20, 30], window=20) == 20
    assert metrics.average_volume([10, 20, 30], window=2) == 25
    assert metrics.average_volume([], window=20) is None


def test_progress_rate_and_delta():
    rate = metrics.progress_rate(40, 100)
    assert rate == 0.4
    delta = metrics.progress_rate_delta_vs_prior_year(0.4, 0.45)
    assert math.isclose(delta, -0.05)


def test_cfo_positive_streak():
    all_positive, streak = metrics.cfo_positive_streak([10, 20, 30])
    assert all_positive is True
    assert streak == 3

    mixed, streak2 = metrics.cfo_positive_streak([-5, 20, 30])
    assert mixed is False
    assert streak2 == 2
