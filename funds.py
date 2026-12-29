"""The index fund trend test in PLAN-FUNDS.md."""
import datetime as dt, json, pathlib, sys, time, urllib.request

import numpy as np

HERE = pathlib.Path(__file__).parent
FUNDS = ["SPY", "IWM", "EFA", "EEM", "VNQ", "TLT", "IEF", "LQD", "GLD", "DBC"]
START, END, MIDDLE, COST = "2007-01-01", "2026-11-30", "2016-12-31", 0.0005


def fetch(symbol):
    out = HERE / "data" / "funds" / f"{symbol.strip('^')}.json"
    if not out.exists():
        out.parent.mkdir(exist_ok=True)
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{symbol}?period1=1104537600&period2={int(time.time())}&interval=1d"
        r = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=30))["chart"]["result"][0]
        values = r["indicators"]["adjclose"][0]["adjclose"]
        out.write_text(json.dumps({dt.datetime.fromtimestamp(t, dt.UTC).date().isoformat(): v for t, v in zip(r["timestamp"], values) if v}))
        time.sleep(0.5)
    return json.loads(out.read_text())


def load():
    """Trading days, prices (days x funds) and the Treasury bill return earned over each day."""
    books, bill = [fetch(f) for f in FUNDS], fetch("^IRX")
    days = sorted(set.intersection(*(set(b) for b in books)))
    rate, cash = 0.0, []
    for before, day in zip([days[0]] + days, days):
        cash.append(rate / 100 * (dt.date.fromisoformat(day) - dt.date.fromisoformat(before)).days / 365)
        rate = bill.get(day, rate)
    return days, np.array([[b[d] for b in books] for d in days]), np.array(cash)


def month_ends(days):
    return [i for i in range(len(days) - 1) if days[i][:7] != days[i + 1][:7]]


def trend_weights(days, prices, months=10):
    """{trade day index: weights}. The signal is from the month end, the trade is one day later."""
    ends, out = month_ends(days), {}
    for k in range(months - 1, len(ends)):
        average = prices[ends[k - months + 1: k + 1]].mean(axis=0)
        out[ends[k] + 1] = (prices[ends[k]] > average) / prices.shape[1]
    return out


def matched_weights(trend, hold):
    """Match exposure averaged through the signal known before each trade."""
    cumulative = 0.
    targets = {}
    for count, i in enumerate(sorted(trend), 1):
        cumulative += float(trend[i].sum())
        targets[i] = hold[i] * (cumulative / count)
    return targets


def simulate(prices, cash, weights, cost=COST, *, exits=None):
    """Daily value of 1 unit of money. weights is {day index: target weights}, traded at that day's close."""
    first = min(weights)
    value, held, spare = [], np.zeros(prices.shape[1]), 1.0
    retired = np.zeros(prices.shape[1], dtype=bool)
    for i in range(first, len(prices)):
        if i > first:
            held, spare = held * prices[i] / prices[i - 1], spare * (1 + cash[i])
        if exits and i in exits:
            # A scheduled liquidation can fall between normal rebalances.
            cols = exits[i]
            spare += held[cols].sum() * (1 - cost)
            held[cols] = 0.
            retired[cols] = True
        if i in weights:
            if exits and np.any(weights[i][retired]):
                raise ValueError("target includes a retired asset")
            total = held.sum() + spare
            total -= cost * np.abs(weights[i] * total - held).sum()
            held = weights[i] * total
            spare = total - held.sum()
        value.append(held.sum() + spare)
    return np.array(value)


def worst_fall(value):
    return float((value / np.maximum.accumulate(value) - 1).min())


def by_month(days, value):
    ends = [0] + [i for i in month_ends(days + ["9999-99"]) if i > 0]
    return value[ends][1:] / value[ends][:-1] - 1


def sharpe(excess):
    return excess.mean(axis=-1) / excess.std(axis=-1) * 12 ** 0.5


def summary(days, value, bills):
    years = (dt.date.fromisoformat(days[-1]) - dt.date.fromisoformat(days[0])).days / 365.25
    return {"yearly_return": round(float((value[-1] / value[0]) ** (1 / years) - 1), 4), "worst_fall": round(worst_fall(value), 4),
            "sharpe": round(float(sharpe(by_month(days, value) - by_month(days, bills))), 3)}


def sharpe_gain(a, b, draws=5000, block=12):
    rng, n = np.random.default_rng(1606), len(a)
    starts = rng.integers(n, size=(draws, n // block + 1))
    i = ((starts[:, :, None] + np.arange(block)) % n).reshape(draws, -1)[:, :n]
    return [round(float(x), 3) for x in np.percentile(sharpe(a[i]) - sharpe(b[i]), [2.5, 97.5])]


def run(days, prices, cash):
    first = next(i for i, d in enumerate(days) if d >= START)
    last = max(i for i, d in enumerate(days) if d <= END) + 1
    days, prices, cash = days[:last], prices[:last], cash[:last]
    keep = lambda w: {i: x for i, x in w.items() if i >= first}
    trend = keep(trend_weights(days, prices))
    n, share = prices.shape[1], float(np.mean([w.sum() for w in trend.values()]))
    hold = {i: np.full(n, 1 / n) for i in trend}
    plans = {"trend": trend, "hold": hold, "hold less": matched_weights(trend, hold),
             "SPY only": {i: np.eye(n)[0] for i in trend}}
    plans |= {f"trend {m} months": {i: w for i, w in trend_weights(days, prices, m).items() if i in trend} for m in (6, 8, 12)}
    values = {k: simulate(prices, cash, w) for k, w in plans.items()}
    bills, d = simulate(prices, cash, {i: np.zeros(n) for i in trend}), days[min(trend):]
    halves = {"first half": [i for i, x in enumerate(d) if x <= MIDDLE], "second half": [i for i, x in enumerate(d) if x > MIDDLE]}
    report = {"control": "expanding_exposure", "from": d[0], "to": d[-1], "share_invested": round(share, 3), "all": {k: summary(d[-len(v):], v, bills[-len(v):]) for k, v in values.items()}}  # the 12-month rule starts a month late
    for name, i in halves.items():
        report[name] = {k: summary([d[x] for x in i], values[k][i], bills[i]) for k in ("trend", "hold", "hold less", "SPY only")}
    excess = {k: by_month(d, values[k]) - by_month(d, bills) for k in ("trend", "hold less")}
    report["sharpe_gain_over_hold_less_95"] = sharpe_gain(excess["trend"], excess["hold less"])
    report["falls_less"] = all(report[p]["trend"]["worst_fall"] > report[p]["hold less"]["worst_fall"] for p in ("all", *halves))
    report["rule_helps"] = report["falls_less"] and report["sharpe_gain_over_hold_less_95"][0] > 0
    report["years"] = {}
    for y in range(2007, 2027):
        i = [k for k, x in enumerate(d) if x[:4] == str(y)]
        i = [max(i[0] - 1, 0)] + i
        report["years"][y] = {k: round(float(values[k][i[-1]] / values[k][i[0]] - 1), 4) for k in ("trend", "hold", "hold less", "SPY only")}
    return report


if __name__ == "__main__":
    days, prices, cash = load()
    if "--check" in sys.argv:
        print(len(days), days[0], days[-1], "bill rate per year now", round(cash[-250:].sum(), 4))
        moves = prices[1:] / prices[:-1] - 1
        for k, f in enumerate(FUNDS):
            i = np.abs(moves[:, k]).argmax()
            print(f, "biggest day", days[i + 1], f"{moves[i, k]:+.1%}", "flat days", int((moves[:, k] == 0).sum()))
        gaps = [(a, b) for a, b in zip(days, days[1:]) if (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days > 4]
        print("gaps over 4 days", gaps)
    else:
        report = run(days, prices, cash)
        (HERE / "results-funds-expanding.json").write_text(json.dumps(report, indent=1) + "\n")
        print(json.dumps(report))
