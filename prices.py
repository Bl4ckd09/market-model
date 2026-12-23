"""Daily prices from Yahoo's public chart feed, then the random sample of releases that can be traded."""
import datetime as dt, json, pathlib, random, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor

from trade import features

DATA = pathlib.Path(__file__).parent / "data"
SAMPLE = 6000
CONFIRM_FROM = "2026-01-27"  # first day of the test half


def fetch(ticker):
    out = DATA / "prices" / f"{ticker}.json"
    if out.exists():
        return
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{ticker}?period1=1714521600&period2={int(time.time())}&interval=1d"
    rows = []
    for wait in (5, 20, 60, None):
        try:
            q = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20))["chart"]["result"][0]
            bars, adj = q["indicators"]["quote"][0], q["indicators"]["adjclose"][0]["adjclose"]
            for t, o, c, a, v in zip(q.get("timestamp", []), bars["open"], bars["close"], adj, bars["volume"]):
                if o and c and a:  # open is put on the same split and dividend basis as the close
                    rows.append([dt.datetime.fromtimestamp(t, dt.UTC).date().isoformat(), o * a / c, a, c, v or 0])
            break
        except urllib.error.HTTPError as e:
            if e.code == 404:
                break  # no such ticker any more
            if wait is None:
                raise
            time.sleep(wait)
        except (KeyError, TypeError, IndexError):
            break
        except Exception:
            if wait is None:
                raise
            time.sleep(wait)
    out.write_text(json.dumps(rows))
    time.sleep(0.2)


def load(ticker):
    return json.loads((DATA / "prices" / f"{ticker}.json").read_text())


if __name__ == "__main__":
    (DATA / "prices").mkdir(parents=True, exist_ok=True)
    releases = json.loads((DATA / "releases.json").read_text())
    tickers = sorted({r["ticker"] for r in releases})
    fetch("SPY")
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch, tickers))
    spy, books = load("SPY"), {t: load(t) for t in tickers}
    count = {"releases": len(releases), "no prices": 0, "too small or too new": 0}
    usable, seen = [], set()
    for r in releases:
        if not books[r["ticker"]]:
            count["no prices"] += 1
            continue
        row = features(books[r["ticker"]], spy, r["date"])
        if row is None or row["price"] < 5 or row["dollar_volume"] < 1e6:
            count["too small or too new"] += 1
        elif (r["ticker"], row["entry"]) not in seen:
            seen.add((r["ticker"], row["entry"]))
            usable.append(r | row)
    random.Random(1606).shuffle(usable)
    sample = sorted(usable[:SAMPLE], key=lambda r: (r["date"], r["id"]))
    (DATA / "sample.json").write_text(json.dumps(sample))
    unseen = sorted((r for r in usable[SAMPLE:] if r["date"] >= CONFIRM_FROM), key=lambda r: (r["date"], r["id"]))
    (DATA / "sample-confirm.json").write_text(json.dumps(unseen))  # see PLAN-CONFIRM.md
    count |= {"usable": len(usable), "sample": len(sample)}
    (DATA / "counts.json").write_text(json.dumps(count))
    print(count)
