import copy
import datetime as dt

import numpy as np

import model
from fast import build_row, valid_quote_time
from test_fast import STOCK, SPY, DAYS, at, z
from trade import features, result


def test_fixed_cut():
    rows = [{"date": f"2026-01-{d}", "exit": f"2026-01-{d+1}"} for d in range(24, 30)]
    for sample in (rows, rows + [rows[-1]] * 10):
        train, test = model.split(sample)
        assert train == rows[:2]
        assert test[0]["date"] == "2026-01-27"


def test_past_scores_only():
    days = ["a"] * 5 + ["b"] * 3 + ["c"] * 2
    scores = np.array([0., 1., 2., 3., 4., -1., 2., 5., 6., 7.])
    positions = model.positions(days, scores)
    assert positions[:8].tolist() == [0] * 5 + [-1, 0, 1]
    for i in range(len(scores)):
        changed = scores.copy()
        changed[i+1:] = -100.
        np.testing.assert_array_equal(model.positions(days, changed)[:i+1], positions[:i+1])
    order = np.random.default_rng(12).permutation(len(days))
    np.testing.assert_array_equal(model.positions(np.array(days)[order], scores[order]), positions[order])
    assert not model.positions(days, np.ones(10)).any()


def test_week_redraw_does_not_reselect(monkeypatch):
    rows = [{"date": "2026-01-27", "entry": "2026-01-28", "y": i} for i in range(5)]
    rows += [{"date": "2026-02-02", "entry": "2026-02-03", "y": i} for i in range(5)]
    calls = []
    original = model.positions
    def trace(days, scores):
        calls.append(len(days))
        return original(days, scores)
    monkeypatch.setattr(model, "positions", trace)
    # A score shift makes four of five positions long. Re-ranking the sides loses that leg.
    scores = np.array([0., 1., 2., 3., 4., -1., 4., 5., 6., 7.])
    row = model.ranges(rows, {"prices": scores}, draws=100)["prices"]
    assert calls == [10]
    assert row["top_minus_bottom"] == 2.496
    assert row["long_count"] == 4 and row["short_count"] == 1
    assert row["top_minus_bottom_95"] is None
    assert 0 < row["valid_spread_draws"] < 100


def test_five_day_labels_do_not_select_the_sample():
    day = DAYS[150]
    assert features(STOCK[:151], SPY, day) == features(STOCK, SPY, day)
    assert result(STOCK[:151], SPY, day) is None
    assert result(STOCK[:155] + STOCK[156:], SPY, day) is None


def intraday(book=STOCK, seconds=0, minutes=None, raw=None, spy=SPY):
    t = at(DAYS[150], 7, 5)
    quote = {"bp": 99.9, "ap": 100.1, "t": (t + dt.timedelta(minutes=2, seconds=seconds)).isoformat()}
    if minutes is None:
        minutes = ([at(d, 16, 0).timestamp() for d in DAYS], [b[2] for b in SPY])
    if raw is None:
        raw = {b[0]: b[2] for b in STOCK}
    return build_row({"date": DAYS[151], "id": "a"}, z(t), quote, book, spy, minutes, raw)


def test_fast_only_uses_available_history():
    a = intraday()
    assert a["date"] == a["entry"] == DAYS[150]
    assert intraday(STOCK[:151], spy=SPY[:151]) == a
    changed = copy.deepcopy(STOCK)
    changed[150][2] *= 10
    for b in [intraday(changed), intraday(raw={}), intraday(STOCK[:150])]:
        assert {k: v for k, v in b.items() if k != "y"} == {k: v for k, v in a.items() if k != "y"}
    assert intraday(STOCK[:150])["y"] is None


def test_invalid_market_times():
    assert isinstance(intraday(seconds=.001), str)
    assert isinstance(intraday(seconds=-901), str)
    assert isinstance(intraday(minutes=([at(DAYS[150], 16, 0).timestamp()], [100.])), str)


def test_quote_boundary_at_nanosecond_precision():
    entry = at(DAYS[150], 7, 7)
    assert valid_quote_time(z(entry), entry)
    assert valid_quote_time(z(entry - dt.timedelta(minutes=15)), entry)
    assert not valid_quote_time(z(entry).replace(".000Z", ".000000001Z"), entry)


def test_missing_outcome_does_not_remove_signal():
    rows = [{"date": DAYS[150], "y": i} for i in range(5)]
    rows += [{"date": DAYS[151], "y": i} for i in range(5)]
    rows[-1]["y"] = None
    report = model.ranges(rows, {"prices": np.tile(np.arange(5.), 2)}, draws=10)["prices"]
    assert report["missing_outcomes"] == 1
    assert report["long_count"] == report["short_count"] == 1
    assert report["top_minus_bottom"] is report["top_minus_bottom_95"] is None
