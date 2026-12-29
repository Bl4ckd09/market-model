import datetime as dt
import json

import numpy as np
import pytest

import coins
import funds


def test_expanding_exposure_ignores_future():
    trend = {4: np.array([.5, .5]), 2: np.array([0., .5]), 9: np.zeros(2)}
    hold = {i: np.array([.5, .5]) for i in trend}
    hold[9] = np.array([1., 0.])
    got = funds.matched_weights(trend, hold)
    np.testing.assert_allclose(got[2], [.25, .25])
    np.testing.assert_allclose(got[4], [.375, .375])
    np.testing.assert_allclose(got[9], [.5, 0.])
    trend[9] = np.ones(2) / 2
    changed = funds.matched_weights(trend, hold)
    for i in (2, 4):
        np.testing.assert_array_equal(got[i], changed[i])


def test_coin_calendar(monkeypatch):
    days = [f"2025-05-{i}" for i in range(23, 29)]
    books = {c: dict.fromkeys(days, 1.) for c in coins.COINS}
    books["EOS"] = dict(zip(days, [1., 2., 3., 999.]))  # partial final bar
    monkeypatch.setattr(coins, "fetch", books.__getitem__)
    actual, prices, live = coins.load()
    assert actual == days
    eos = coins.COINS.index("EOS")
    assert live[:, eos].tolist() == [True]*3 + [False]*3
    assert prices[:, eos].tolist() == [1., 2., 3., 3., 3., 3.]
    del books["ETH"][days[2]]
    with pytest.raises(ValueError, match="ETH"):
        coins.load()


def test_sell_at_last_close_before_monday():
    prices = np.array([[1., 1.], [1., 2.], [1., 2.], [1., 2.]])
    targets = {0: np.array([.5, .5]), 2: np.array([1., 0.])}
    v = funds.simulate(prices, np.zeros(4), targets, .01, exits={1: [1]})
    # Buy both, sell the second holding only, then invest the spare cash.
    sale = .99 * .99
    np.testing.assert_allclose(v, [.99, .495 + sale, .495 + sale*.99, .495 + sale*.99])
    targets[2] = np.array([.5, .5])
    with pytest.raises(ValueError, match="retired"):
        funds.simulate(prices, np.zeros(4), targets, .01, exits={1: [1]})


@pytest.mark.parametrize("module", [coins, funds])
def test_report_uses_causal_control(module, monkeypatch):
    is_coin = module is coins
    start = dt.date(2018 if is_coin else 2005, 1, 1)
    end = dt.date.fromisoformat(module.END)
    days = [(start + dt.timedelta(i)).isoformat() for i in range((end-start).days+1)]
    n = len(coins.COINS) if is_coin else len(funds.FUNDS)
    prices = np.cumprod(1 + np.random.default_rng(3).normal(0, .01, (len(days), n)), axis=0)
    cash = np.full(len(days), .00001)
    live = np.ones_like(prices, dtype=bool)
    if is_coin:
        live[days.index("2025-05-26"):, coins.COINS.index("EOS")] = False
    original = module.simulate
    seen = []

    def record(p, r, w, *args, **kwargs):
        seen.append((w, kwargs.get("exits")))
        return original(p, r, w, *args, **kwargs)

    monkeypatch.setattr(module, "simulate", record)

    def run():
        seen.clear()
        result = module.run(days, prices, live, cash) if is_coin else module.run(days, prices, cash)
        json.dumps(result, allow_nan=False)
        assert result["control"] == "expanding_exposure"
        if is_coin:
            assert seen[0][1] == {days.index("2025-05-25"): [coins.COINS.index("EOS")]}
        return seen[2][0]

    before = run()
    pivot = len(days) // 2
    prices[pivot:] = prices[pivot-1] * .5
    after = run()
    for i in before:
        if i < pivot:
            np.testing.assert_array_equal(before[i], after[i])
