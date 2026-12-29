"""Scores the faster test once. See PLAN-FAST.md."""
import bisect, collections, datetime as dt, json, math, pathlib, re, sys

import numpy as np

from clock import close_of, schedule
from model import DATA, fit_predict, ranges, split
from prices import CONFIRM_FROM, load as history
from trade import features

COLUMNS = ["move", "ret1", "ret5", "ret20", "ret120", "vol20", "volume_jump", "log_dollar_volume", "gap", "open_now"]
EXIT_COST = 0.0005


def moment(text):
    value = dt.datetime.fromisoformat(text)
    if value.tzinfo is None:
        raise ValueError("timestamp requires a UTC offset")
    return value


def valid_quote_time(text, entry):
    # datetime truncates nanoseconds. A quote one ns after entry is still future data.
    age = entry - moment(text)
    fraction = re.search(r"[.,](\d+)", text)
    after = age == dt.timedelta(0) and fraction and fraction[1][6:].strip("0")
    return not after and dt.timedelta(0) <= age <= dt.timedelta(minutes=15)


def build_row(r, accepted, quote, book, spy, spy_minutes, raw):
    """One trade, or the reason it is left out. spy_minutes is (sorted minute ends, closes). raw is {day: raw close}."""
    plan = schedule(accepted, [b[0] for b in spy])
    if plan is None:
        return "outside trading time"
    if (not quote or not 0 < quote["bp"] <= quote["ap"] < math.inf
            or not valid_quote_time(quote["t"], plan["enter"])):
        return "no usable quote"
    middle = (quote["bp"] + quote["ap"]) / 2
    gap = (quote["ap"] - quote["bp"]) / middle
    if gap > 0.05:
        return "spread above 5%"
    known = features(book, spy, plan["last_day"], hold=1)  # uses only days that had closed before entry
    if known is None or known["price"] < 5 or known["dollar_volume"] < 1e6:
        return "too small or too new"
    adjusted, last, exit_day = {b[0]: b[2] for b in book}, plan["last_day"], plan["exit"]
    entry_day = plan["enter"].date().isoformat()

    def market(when):
        i = bisect.bisect_right(spy_minutes[0], when.timestamp()) - 1
        return spy_minutes[1][i] if i >= 0 else None

    start, prior = market(plan["enter"]), market(close_of(last))
    if not start or not prior:
        return "no prior SPY price"
    # Daily adjustment factors only become available after the close.
    # They may put the outcome on a common basis, never the entry signal.
    y = None
    end = market(close_of(exit_day))
    if (entry_day in adjusted and exit_day in adjusted and raw.get(entry_day)
            and spy_minutes[0][-1] >= close_of(exit_day).timestamp() and end):
        entry = middle * adjusted[entry_day] / raw[entry_day]
        y = adjusted[exit_day] / entry - end / start
    return known | {"id": r["id"], "date": entry_day, "entry": entry_day,
                    "exit": exit_day, "gap": gap, "open_now": float(plan["open_now"]),
                    "move": middle / known["price"] - start / prior,
                    "log_dollar_volume": math.log(known["dollar_volume"]), "cost": gap / 2 + EXIT_COST,
                    "y": y}


def load(name=""):
    read = lambda name: json.loads((DATA / name).read_text())
    times, daily, minutes, spy = read(f"times{name}.json"), read(f"daily_raw{name}.json"), read("spy_minutes.json"), history("SPY")
    minutes = ([moment(t).timestamp() + 60 for t, _ in minutes], [c for _, c in minutes])
    daily = {s: {t[:10]: c for t, c in b} for s, b in daily.items()}
    rows, dropped = [], collections.Counter()
    for r in read(f"sample{name}.json"):
        answers, quote = DATA / "jev" / f"{r['id']}.json", DATA / "quotes" / f"{r['id']}.json"
        if not answers.exists() or r["id"] not in times:
            dropped["no Jev answer or no time"] += 1
            continue
        row = build_row(r, times[r["id"]], json.loads(quote.read_text()) if quote.exists() else None,
                        history(r["ticker"]), spy, minutes, daily.get(r["ticker"], {}))
        if isinstance(row, str):
            dropped[row] += 1
        else:
            rows.append(row | json.loads(answers.read_text())["answers"])
    return sorted(rows, key=lambda r: r["date"]), dict(dropped)


def evaluate(train, test, questions):
    asked, chosen, predictions = [q for q in questions if q != "direct_guess"], {}, {}
    for name, columns in (("prices", COLUMNS), ("prices+jev", COLUMNS + asked)):
        predictions[name], best, cv = fit_predict(train, test, columns)
        chosen[name] = {"setting": best, "training_score": round(cv, 4)}
    predictions["jev guess alone"] = np.array([r["direct_guess"] for r in test])
    return {"method": "prior_entry_days_v1", "cutoff": CONFIRM_FROM,
            "train": len(train), "test": len(test), "chosen": chosen, "models": ranges(test, predictions)}


if __name__ == "__main__":
    out = pathlib.Path(__file__).parent / "results-fast.json"
    if out.exists():
        sys.exit("The test half was already scored. Read results-fast.json.")
    rows, dropped = load()
    print(len(rows), "trades, left out:", dropped)
    if "--check" in sys.argv:  # looks at the inputs only, never at results in the test half
        train, _ = split(rows)
        for c in ("move", "gap", "open_now", "cost", "y"):
            print(c, np.round(np.quantile([r[c] for r in train], [0, 0.01, 0.5, 0.99, 1]), 4))
        sys.exit()
    report = {"left_out": dropped} | evaluate(*split(rows), json.loads((DATA.parent / "questions.json").read_text()))
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
