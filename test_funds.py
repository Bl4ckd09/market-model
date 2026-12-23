import datetime as dt

import numpy as np

from funds import by_month, month_ends, sharpe_gain, simulate, trend_weights, worst_fall

DAYS = [d.isoformat() for d in (dt.date(2020, 1, 1) + dt.timedelta(k) for k in range(900)) if d.weekday() < 5]
P = np.cumprod(1 + np.random.default_rng(0).normal(0, 0.01, (len(DAYS), 3)), axis=0)


def test_signal_uses_only_the_past_and_trades_a_day_later():
    w = trend_weights(DAYS, P)
    trade = sorted(w)[5]
    assert trade - 1 in month_ends(DAYS)
    changed = P.copy()
    changed[trade:] *= 5
    assert (trend_weights(DAYS, changed)[trade] == w[trade]).all()
    value = [simulate(x, np.zeros(len(DAYS)), {i: v for i, v in w.items() if i <= trade}) for x in (P, changed)]
    n = trade - min(w)
    assert np.allclose(value[0][:n], value[1][:n])


def test_average_by_hand():
    ends = month_ends(DAYS)[:10]
    assert ((P[ends[-1]] > P[ends].mean(axis=0)) / 3 == trend_weights(DAYS, P)[ends[-1] + 1]).all()


def test_simulate_by_hand():
    prices, cash = np.array([[10.0, 20], [11, 20], [11, 10]]), np.array([0, 0.01, 0.01])
    v = simulate(prices, cash, {0: np.array([0.5, 0.0]), 1: np.array([0.0, 0.5])}, cost=0)
    assert np.allclose(v, [1, 1.055, 1.055 * (0.25 + 0.505)])
    assert np.isclose(simulate(prices, cash * 0, {0: np.array([1.0, 0.0])}, cost=0.01)[0], 0.99)


def test_worst_fall_months_and_range():
    assert np.isclose(worst_fall(np.array([1, 2, 1, 3, 2.4])), -0.5)
    v = np.linspace(1, 2, len(DAYS))
    assert np.isclose(np.prod(1 + by_month(DAYS, v)), 2)
    a = np.random.default_rng(1).normal(0.01, 0.03, 240)
    assert sharpe_gain(a, a) == [0, 0] and sharpe_gain(a + 0.02, a)[0] > 0
