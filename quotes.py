"""Gets the quote at each entry, SPY by the minute and raw daily closes from Alpaca. Asks for the keys and does not save them."""
import datetime as dt, getpass, json, os, sys, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

from clock import schedule
from prices import DATA, load

RATE = 180 / 60  # requests a second. The free plan allows 200 a minute
KEYS, lock, next_slot = {}, threading.Lock(), [0.0]


def get(path, **query):
    url = f"https://data.alpaca.markets/v2/stocks/{path}?" + urllib.parse.urlencode({"feed": "sip"} | query)
    for wait in (5, 30, 60, None):
        with lock:
            slot = max(time.monotonic(), next_slot[0])
            next_slot[0] = slot + 1 / RATE
        time.sleep(max(0, slot - time.monotonic()))
        try:
            return json.load(urllib.request.urlopen(urllib.request.Request(url, headers=KEYS), timeout=40))
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                sys.exit(f"Alpaca refused the request ({e.code}): {e.read()[:200]!r}")
            if e.code in (400, 404, 422):
                return None  # a ticker it does not know
            if wait is None:
                raise
        except OSError:
            if wait is None:
                raise
        time.sleep(wait)


def bars(symbols, **query):
    out, token = {}, None
    while True:
        page = get("bars", symbols=symbols, limit=10000, adjustment="raw", **query, **({"page_token": token} if token else {}))
        if page is None and "," in symbols:  # one bad ticker fails the whole group, so split it
            names = symbols.split(",")
            half = len(names) // 2
            return bars(",".join(names[:half]), **query) | bars(",".join(names[half:]), **query)
        for s, b in ((page or {}).get("bars") or {}).items():
            out.setdefault(s, []).extend([x["t"], x["c"]] for x in b)
        token = (page or {}).get("next_page_token")
        if not token:
            return out


def quote(job):
    r, enter = job
    out = DATA / "quotes" / f"{r['id']}.json"
    if not out.exists():
        utc = lambda t: t.astimezone(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        page = get(f"{urllib.parse.quote(r['ticker'])}/quotes", start=utc(enter - dt.timedelta(minutes=15)), end=utc(enter), sort="desc", limit=1)
        out.write_text(json.dumps(((page or {}).get("quotes") or [None])[0]))


def login():
    KEYS.update({"APCA-API-KEY-ID": os.environ.get("APCA_API_KEY_ID") or getpass.getpass("Alpaca key ID (hidden): ").strip(),
             "APCA-API-SECRET-KEY": os.environ.get("APCA_API_SECRET_KEY") or getpass.getpass("Alpaca secret key (hidden): ").strip()})
    test = get("SPY/quotes", start="2025-02-03T21:00:00Z", end="2025-02-03T21:05:00Z", sort="desc", limit=1)
    print("keys work, SPY test quote:", test["quotes"][0]["bp"], test["quotes"][0]["ap"], flush=True)


def main(sample, times, name=""):
    (DATA / "quotes").mkdir(exist_ok=True)
    days = [b[0] for b in load("SPY")]
    plans = [(r, schedule(times[r["id"]], days)) for r in sample if r["id"] in times]
    jobs = [(r, p["enter"]) for r, p in plans if p]
    span = {"start": "2024-12-30", "end": "2026-12-19"}
    if not (DATA / "spy_minutes.json").exists():
        (DATA / "spy_minutes.json").write_text(json.dumps(bars("SPY", timeframe="1Min", **span)["SPY"]))
        print("SPY minutes saved", flush=True)
    if not (DATA / f"daily_raw{name}.json").exists():
        names, daily = sorted({r["ticker"] for r, _ in jobs}), {}
        for i in range(0, len(names), 100):
            daily |= bars(",".join(names[i:i + 100]), timeframe="1Day", **span)
        (DATA / f"daily_raw{name}.json").write_text(json.dumps(daily))
        print("daily closes saved for", len(daily), "stocks", flush=True)
    with ThreadPoolExecutor(6) as pool:
        for n, _ in enumerate(pool.map(quote, jobs), 1):
            if n % 500 == 0:
                print(f"{n} of {len(jobs)} quotes", flush=True)
    print(f"done: {len(jobs)} quotes")


if __name__ == "__main__":
    login()
    main(json.loads((DATA / "sample.json").read_text()), json.loads((DATA / "times.json").read_text()))
