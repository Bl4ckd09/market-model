import copy, datetime as dt

import numpy as np
import pytest

from clock import NY, schedule
from fast import build_row
from test_market import bars

STOCK, SPY = bars(1), bars(2)
DAYS = [b[0] for b in SPY]


def at(day, hour, minute):
    return dt.datetime.combine(dt.date.fromisoformat(day), dt.time(hour, minute), NY)


def z(when):
    return when.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")


@pytest.mark.parametrize("hour, minute, exit_day, last_day, open_now", [
    (7, 0, 150, 149, False), (10, 0, 150, 149, True), (15, 30, 151, 149, True), (16, 5, 151, 150, False)])
def test_schedule(hour, minute, exit_day, last_day, open_now):
    plan = schedule(z(at(DAYS[150], hour, minute)), DAYS)
    assert (plan["exit"], plan["last_day"], plan["open_now"]) == (DAYS[exit_day], DAYS[last_day], open_now)


def test_schedule_skips_nights_and_weekends_and_knows_half_days():
    assert schedule(z(at(DAYS[150], 21, 0)), DAYS) is None
    assert schedule("2025-02-01T15:00:00.000Z", DAYS) is None
    assert schedule("2025-07-03T17:30:00.000Z", DAYS)["last_day"] == "2025-07-03"  # 13:30, after the early close


def row(book, middle=100.0, raw=None, hour=16):
    t = at(DAYS[150], hour, 5)
    quote = {"bp": middle * 0.999, "ap": middle * 1.001, "t": z(t).replace(".000Z", ".123456789Z")}
    ends = [at(d, 16, 0).timestamp() for d in DAYS]
    raw = raw or {b[0]: b[2] for b in STOCK}
    return build_row({"id": "a", "date": DAYS[150]}, z(t), quote, book, SPY, (ends, [b[2] for b in SPY]), raw)


def test_inputs_ignore_prices_after_entry():
    later = copy.deepcopy(STOCK)
    for b in later[151:]:
        b[1:4] = [x * 2 for x in b[1:4]]
    a, b = row(STOCK), row(later)
    assert {k: v for k, v in a.items() if k != "y"} == {k: v for k, v in b.items() if k != "y"}
    assert b["y"] > a["y"] + 0.5
    morning = copy.deepcopy(STOCK)  # a 07:05 filing must not see that day's close, apart from the split factor
    morning[150][4] *= 50
    assert row(STOCK, hour=7)["volume_jump"] == row(morning, hour=7)["volume_jump"]


def test_result_by_hand_and_split_basis():
    out = row(STOCK)
    assert np.isclose(out["y"], STOCK[151][2] / 100 - SPY[151][2] / SPY[150][2])
    halved = row(STOCK, 200.0, {b[0]: b[2] * 2 for b in STOCK})  # raw prices before a 2 for 1 split
    assert np.isclose(halved["y"], out["y"]) and np.isclose(out["cost"], 0.0015)
