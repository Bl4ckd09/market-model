"""The slow crypto trend test in PLAN-COINS.md. Reuses the simulator from the fund test."""
import datetime as dt, json, pathlib, sys, time, urllib.request

import numpy as np

import funds
from funds import by_month, sharpe_gain, simulate, summary

HERE = pathlib.Path(__file__).parent
COINS = ["BTC", "ETH", "XRP", "EOS", "XLM", "LTC", "TRX", "ADA"]
START, END, MIDDLE, COST = "2019-01-01", "2026-12-20", "2022-12-31", 0.002


# Binance announced on May 14 that EOS/USDT would stop at 03:00 UTC May 26.
# The May 26 candle is partial. Use the preceding full UTC close for the exit.
LAST_FULL_CLOSE = {"EOS": "2025-05-25"}


def fetch(coin):
    out = HERE / "data" / "coins" / f"{coin}.json"
    if not out.exists():
        out.parent.mkdir(exist_ok=True)
        rows, start = {}, 1514764800000  # 1 January 2018
        while True:
            url = f"https://data-api.binance.vision/api/v3/klines?symbol={coin}USDT&interval=1d&limit=1000&startTime={start}"
            page = json.load(urllib.request.urlopen(url, timeout=30))
            rows |= {dt.datetime.fromtimestamp(k[0] / 1000, dt.UTC).date().isoformat(): float(k[4]) for k in page}
            if len(page) < 1000:
                break
            start = page[-1][0] + 86_400_000
            time.sleep(0.2)
        out.write_text(json.dumps(rows))
    return json.loads(out.read_text())


def load():
    """Only known departures allow a stale value, and only after liquidation."""
    books = [fetch(c) for c in COINS]
    first, last = max(min(b) for b in books), min(END, max(max(b) for b in books))
    days = [(dt.date.fromisoformat(first) + dt.timedelta(k)).isoformat() for k in range((dt.date.fromisoformat(last) - dt.date.fromisoformat(first)).days + 1)]
    prices, alive = np.zeros((len(days), len(COINS))), np.zeros((len(days), len(COINS)), bool)
    for c, b in enumerate(books):
        coin = COINS[c]
        end = LAST_FULL_CLOSE.get(coin, last)
        for i, d in enumerate(days):
            if d > end:
                if i == 0:
                    raise ValueError(f"{coin}: no observed final close")
                prices[i, c] = prices[i - 1, c]  # valuation placeholder only
                continue
            if d not in b or not np.isfinite(b[d]) or b[d] <= 0:
                raise ValueError(f"{coin}: missing or invalid close on {d}")
            prices[i, c] = b[d]
            alive[i, c] = True
    return days, prices, alive


def sundays(days):
    return [i for i in range(len(days) - 1) if dt.date.fromisoformat(days[i]).weekday() == 6]


def shares(alive, i):
    """Equal shares of the coins still trading on day i."""
    return alive[i] / alive[i].sum()


def trend_weights(days, prices, alive, weeks=20):
    ends, out = sundays(days), {}
    for k in range(weeks - 1, len(ends)):
        up = prices[ends[k]] > prices[ends[k - weeks + 1: k + 1]].mean(axis=0)
        out[ends[k] + 1] = up * shares(alive, ends[k] + 1)
    return out


def run(days, prices, alive, bill):
    last = days.index(END) + 1
    days, prices, alive, bill = days[:last], prices[:last], alive[:last], bill[:last]
    first = next(i for i, d in enumerate(days) if d >= START)
    rule = lambda a, weeks=20: {i: w for i, w in trend_weights(days, prices, a, weeks).items() if i >= first}
    trend, btc = rule(alive), np.zeros_like(alive)
    btc[:, 0] = alive[:, 0]
    exits = {}
    for coin, day in LAST_FULL_CLOSE.items():
        if days[0] <= day <= days[-1]:
            exits.setdefault(days.index(day), []).append(COINS.index(coin))
    share, none = float(np.mean([w.sum() for w in trend.values()])), np.zeros(len(days))
    hold = {i: shares(alive, i) for i in trend}
    plans = {"trend": trend, "hold": hold, "hold less": funds.matched_weights(trend, hold),
             "bitcoin only": {i: shares(btc, i) for i in trend}, "bitcoin trend": rule(btc)}
    plans |= {f"trend {w} weeks": {i: x for i, x in rule(alive, w).items() if i in trend} for w in (10, 15, 30)}
    values = {k: simulate(prices, none, w, COST, exits=exits) for k, w in plans.items()}
    values |= {f"{k}, 0.5% cost": simulate(prices, none, plans[k], 0.005, exits=exits) for k in ("trend", "hold less")}
    bills, d = simulate(prices, bill, {i: np.zeros(len(COINS)) for i in trend}, 0), days[min(trend):]
    main = ("trend", "hold", "hold less", "bitcoin only")
    halves = {"first half": [i for i, x in enumerate(d) if x <= MIDDLE], "second half": [i for i, x in enumerate(d) if x > MIDDLE]}
    end = lambda k: round(float(10000 * values[k][-1] / values[k][0]))
    report = {"control": "expanding_exposure", "last_full_close": LAST_FULL_CLOSE,
              "from": d[0], "to": d[-1], "share_invested": round(share, 3),
              "all": {k: summary(d[-len(v):], v, bills[-len(v):]) | {"10000_became": end(k)} for k, v in values.items()}}
    for name, i in halves.items():
        report[name] = {k: summary([d[x] for x in i], values[k][i], bills[i]) for k in main}
    excess = {k: by_month(d, values[k]) - by_month(d, bills) for k in ("trend", "hold less")}
    report["sharpe_gain_over_hold_less_95"] = sharpe_gain(excess["trend"], excess["hold less"], block=6)
    report["falls_less"] = all(report[p]["trend"]["worst_fall"] > report[p]["hold less"]["worst_fall"] for p in ("all", *halves))
    report["rule_helps"] = report["falls_less"] and report["sharpe_gain_over_hold_less_95"][0] > 0
    report["years"] = {}
    for y in range(2019, 2027):
        i = [k for k, x in enumerate(d) if x[:4] == str(y)]
        i = [max(i[0] - 1, 0)] + i
        report["years"][y] = {k: round(float(values[k][i[-1]] / values[k][i[0]] - 1), 3) for k in main}
    return report


def bill_returns(days):
    rates, rate, out = funds.fetch("^IRX"), 0.0, []
    for d in days:
        out.append(rate / 100 / 365)
        rate = rates.get(d, rate)
    return np.array(out)


if __name__ == "__main__":
    days, prices, alive = load()
    if "--check" in sys.argv:
        print(len(days), days[0], days[-1])
        for c, coin in enumerate(COINS):
            b = fetch(coin)
            move = prices[1:, c] / prices[:-1, c] - 1
            i = np.abs(move).argmax()
            print(coin, min(b), max(b), "missing days", sum(d not in b for d in days if d <= max(b)), "biggest day", days[i + 1], f"{move[i]:+.0%}")
    else:
        report = run(days, prices, alive, bill_returns(days))
        (HERE / "results-coins-expanding.json").write_text(json.dumps(report, indent=1) + "\n")
