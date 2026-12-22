import copy, datetime as dt

import numpy as np

from download import text_of
from model import PRICE, evaluate, ranges, split
from trade import features, result


def bars(seed, n=200):
    rng, price, out, day = np.random.default_rng(seed), 100.0, [], dt.date(2025, 1, 1)
    while len(out) < n:
        if day.weekday() < 5:
            start = price * (1 + rng.normal(0, 0.01))
            price = start * (1 + rng.normal(0, 0.01))
            out.append([day.isoformat(), start, price, price, 1e6])
        day += dt.timedelta(1)
    return out


def test_entry_is_after_the_filing_and_features_ignore_the_future():
    stock, spy = bars(1), bars(2)
    filed = stock[150][0]
    before = features(stock, spy, filed)
    assert before["entry"] == stock[151][0] and before["exit"] == stock[155][0]
    changed = copy.deepcopy(stock)
    for b in changed[151:]:
        b[1:4] = [x * 3 for x in b[1:4]]
        b[4] *= 9
    assert features(changed, spy, filed) == before
    changed[153][2] *= 2  # the middle of the trade does not matter, the exit does
    assert np.isclose(result(changed, spy, filed), result(stock, spy, filed))
    changed[155][2] *= 2
    assert not np.isclose(result(changed, spy, filed), result(stock, spy, filed))


def test_weekend_filing_enters_on_monday():
    stock, spy = bars(1), bars(2)
    friday = next(b[0] for b in stock[100:] if dt.date.fromisoformat(b[0]).weekday() == 4)
    saturday = (dt.date.fromisoformat(friday) + dt.timedelta(1)).isoformat()
    assert dt.date.fromisoformat(features(stock, spy, saturday)["entry"]).weekday() == 0
    assert features(stock, spy, saturday)["entry"] == features(stock, spy, friday)["entry"]


def sample(effect, seed, n=2400):
    rng, rows = np.random.default_rng(seed), []
    for i in range(n):
        day = dt.date(2025, 1, 1) + dt.timedelta(i * 600 // n)
        r = {c: rng.normal() for c in PRICE} | {"id": str(i), "date": day.isoformat(), "exit": (day + dt.timedelta(7)).isoformat()}
        r |= {"raised": rng.random(), "direct_guess": rng.random()}
        r["y"] = effect * (r["raised"] - 0.5) + rng.normal(0, 0.08)
        rows.append(r)
    words = {r["id"]: " ".join(rng.choice([a + b for a in ("sales", "profit", "cost") for b in "abcdefghijklmnopqrstuvwxyz"], 30)) for r in rows}
    return rows, words


def test_training_trades_end_before_the_test_half():
    train, test = split(sample(0, 1)[0])
    assert max(r["exit"] for r in train) < min(r["date"] for r in test)


def test_finds_a_planted_signal_and_not_a_missing_one():
    found = evaluate(*sample(0.1, 1), ["raised", "direct_guess"])["models"]["prices+jev"]
    assert found["gain_95"][0] > 0 and found["rank_corr"] > 0.2
    nothing = evaluate(*sample(0, 2), ["raised", "direct_guess"])["models"]["prices+jev"]
    assert nothing["rank_corr_95"][0] < 0.03 and nothing["rank_corr"] < 0.06


def test_range_is_wider_when_weeks_move_together():
    rows, _ = sample(0, 3)
    rng = np.random.default_rng(0)
    p = np.array([r["raised"] for r in rows])
    alone = ranges(rows, {"prices": p}, 300)["prices"]["rank_corr_95"]
    week = [dt.date.fromisoformat(r["date"]).isocalendar()[:2] for r in rows]
    shock = {w: rng.normal(0, 0.3) for w in set(week)}
    for r, w in zip(rows, week):
        r["y"] += shock[w] * (r["raised"] - 0.5) * 3
    together = ranges(rows, {"prices": p}, 300)["prices"]["rank_corr_95"]
    assert together[1] - together[0] > alone[1] - alone[0]


def test_text_of_drops_markup():
    assert text_of("<style>x</style><p>Net&nbsp;sales <b>rose</b></p><p>8%</p>") == "Net sales rose \n8%".replace(" \n", "\n")
