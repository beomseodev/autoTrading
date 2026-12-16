import math
from datetime import date,timedelta

import pytest
from app.alert_rules import PARAMS, HOLDING_TYPES, INFORMATION_TYPES, evaluate_rule, minimum_bars, normalize_rule


def bars(prices, volume=10):
    return [{"date":str(date(2020,1,1)+timedelta(days=i)),"close": x, "volume": volume} for i,x in enumerate(prices)]


@pytest.mark.parametrize("kind,params,prices,expected", [
    ("price_ma_cross", {"period": 2}, [3, 2, 4], ["up"]),
    ("price_ma_cross", {"period": 2}, [1, 2, 3], []),
    ("ma_cross", {"shortPeriod": 2, "longPeriod": 3}, [4, 3, 2, 6], ["up"]),
    ("price_cross", {"price": 10}, [10, 11], ["up"]),
    ("price_cross", {"price": 10}, [9, 10], []),
    ("daily_change", {"thresholdPct": 5}, [100, 105], ["up"]),
    ("range_breakout", {"period": 2}, [3, 2, 4], ["up"]),
    ("range_breakout", {"period": 2}, [3, 2, 3], []),
    ("volume_spike", {"period": 2}, [3, 2, 4], []),
    ("drawdown_cross", {"period": 3, "thresholdPct": 10}, [100, 100, 100, 90], ["drawdown"]),
    ("rsi_cross", {"period": 2}, [100] * 5, []),
    ("macd_cross", {"fastPeriod": 2, "slowPeriod": 3, "signalPeriod": 2}, [3] * 6, []),
    ("bollinger_cross", {"period": 2, "stddev": .5}, [3, 2, 4], ["upper_exit"]),
])
def test_signals(kind, params, prices, expected):
    result = evaluate_rule(kind, params, bars(prices))
    assert result["triggers"] == expected
    assert result["status"] == ("signal" if expected else "no_signal")


def test_ma200_band_only_alerts_on_a_new_side():
    data = bars([100] * 200 + [102, 100, 102, 98, 100, 98, 102])
    results = [evaluate_rule("ma200_band", {}, data[:end]) for end in range(201, len(data) + 1)]
    assert [r["triggers"] for r in results] == [["up"], [], [], ["down"], [], [], ["up"]]
    assert [r["side"] for r in results] == ["up", "up", "up", "down", "down", "down", "up"]
    assert results[0]["values"]["sma"] == 100.01
    assert results[0]["values"]["gapPct"] == pytest.approx((102 / 100.01 - 1) * 100)


@pytest.mark.parametrize("offset", [1, -1])
def test_ma200_band_exact_boundary_keeps_previous_side(offset):
    prices = [100, 100 - offset] + [100] * 198 + [100 + offset]
    result = evaluate_rule("ma200_band", {}, bars(prices))
    assert result["values"]["gapPct"] == offset
    assert result["triggers"] == [] and result["side"] is None


@pytest.mark.parametrize("kind", [k for k in PARAMS if k not in HOLDING_TYPES+INFORMATION_TYPES])
def test_minimum_and_validation(kind):
    params = {"price": 10} if kind == "price_cross" else {}
    p = normalize_rule(kind, params)
    n = minimum_bars(kind, p)
    assert evaluate_rule(kind, p, bars([10] * (n - 1)))["status"] == "insufficient_data"
    complete=bars([10]*n)
    if kind=='relative_performance':complete=[{**b,'referenceClose':10} for b in complete]
    assert evaluate_rule(kind, p, complete)["status"] == "no_signal"
    with pytest.raises(ValueError):
        normalize_rule(kind, {**params, "userId": "forged"})


@pytest.mark.parametrize("price", [math.nan, math.inf, 0, -1])
def test_invalid_prices(price):
    assert evaluate_rule("price_cross", {"price": 10}, bars([10, price]))["status"] == "invalid_data"


def test_volume_and_rsi_boundaries():
    data = bars([10, 10, 10]); data[-1]["volume"] = 20
    assert evaluate_rule("volume_spike", {"period": 2}, data)["triggers"] == ["volume"]
    assert evaluate_rule("volume_spike", {"period": 2}, bars([10] * 3, 0))["status"] == "invalid_data"
    assert evaluate_rule("rsi_cross", {"period": 2}, bars([10] * 4))["values"]["value"] == 50
    assert evaluate_rule("rsi_cross", {"period": 2}, bars([10, 11, 12, 13]))["values"]["value"] == 100


def test_200_day_cross_and_direction():
    data = bars([10] * 200 + [11])
    assert evaluate_rule("price_ma_cross", {}, data)["triggers"] == ["up"]
    assert evaluate_rule("price_ma_cross", {"direction": "down"}, data)["triggers"] == []
    assert evaluate_rule("price_ma_cross", {}, data + bars([12]))["triggers"] == []


@pytest.mark.parametrize("kind,params,prices,expected", [
    ("price_ma_cross", {"period":2,"average":"ema"}, [1,2,1], ["down"]),
    ("ma_cross", {"shortPeriod":2,"longPeriod":3}, [2,3,4,.5], ["down"]),
    ("price_cross", {"price":10}, [10,9], ["down"]),
    ("daily_change", {"thresholdPct":5}, [100,95], ["down"]),
    ("rsi_cross", {"period":2,"level":70}, [1,2,3,1], ["down"]),
    ("rsi_cross", {"period":2,"direction":"up"}, [3,2,1,4], ["up"]),
    ("range_breakout", {"period":2}, [3,2,1], ["down"]),
    ("macd_cross", {"fastPeriod":2,"slowPeriod":3,"signalPeriod":2}, [5,4,3,2,10], ["up"]),
    ("macd_cross", {"fastPeriod":2,"slowPeriod":3,"crossMode":"zero"}, [3,2,1,10], ["up"]),
    ("bollinger_cross", {"period":2,"stddev":.5,"event":"lower_exit"}, [2,3,1], ["lower_exit"]),
    ("bollinger_cross", {"period":2,"stddev":.5,"event":"lower_reentry"}, [2,1,3], ["lower_reentry"]),
    ("bollinger_cross", {"period":2,"stddev":.5,"event":"upper_reentry"}, [1,3,2], ["upper_reentry"]),
    ("drawdown_cross", {"period":3,"thresholdPct":10}, [100,100,90,89], []),
])
def test_other_directions_and_reentry(kind, params, prices, expected):
    assert evaluate_rule(kind,params,bars(prices))["triggers"] == expected


@pytest.mark.parametrize("kind,params", [
    ("ma_cross",{"shortPeriod":50,"longPeriod":50}),
    ("macd_cross",{"fastPeriod":26,"slowPeriod":12}),
    ("price_cross",{"price":float('inf')}),
    ("price_ma_cross",{"period":2.5}),
    ("daily_change",{"thresholdPct":0}),
    ("volume_spike",{"multiple":1}),
])
def test_invalid_parameter_combinations(kind,params):
    with pytest.raises(ValueError):
        normalize_rule(kind,params)
