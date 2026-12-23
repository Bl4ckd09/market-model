import datetime as dt

import numpy as np

from coins import shares, trend_weights
from funds import simulate

DAYS = [(dt.date(2020, 1, 1) + dt.timedelta(k)).isoformat() for k in range(400)]
P = np.cumprod(1 + np.random.default_rng(0).normal(0, 0.03, (400, 3)), axis=0)
ALL = np.ones((400, 3), bool)


def test_signal_is_sunday_and_trade_is_monday_and_blind_to_the_future():
    w = trend_weights(DAYS, P, ALL)
    assert {dt.date.fromisoformat(DAYS[i]).weekday() for i in w} == {0}
    trade = sorted(w)[4]
    changed = P.copy()
    changed[trade:] *= 5
    assert (trend_weights(DAYS, changed, ALL)[trade] == w[trade]).all()
    past = [trade - 1 - 7 * k for k in range(20)]
    assert ((P[trade - 1] > P[past].mean(axis=0)) / 3 == w[trade]).all()


def test_dead_coin_is_sold_and_its_share_goes_to_the_others():
    alive = ALL.copy()
    alive[200:, 2] = False
    assert np.allclose(shares(alive, 199), 1 / 3) and np.allclose(shares(alive, 200), [0.5, 0.5, 0])
    assert all(w[2] == 0 for i, w in trend_weights(DAYS, P, alive).items() if i >= 200)


def test_cost_by_hand():
    v = simulate(np.array([[1.0], [2.0]]), np.zeros(2), {0: np.array([1.0]), 1: np.array([0.0])}, 0.002)
    assert np.allclose(v, [0.998, 0.998 * 2 * 0.998], atol=1e-5)
