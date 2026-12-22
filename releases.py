"""Lists earnings press releases (8-K item 2.02, exhibit 99.1) from SEC full-text search, one file per day."""
import datetime as dt, json, pathlib, re, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

DATA = pathlib.Path(__file__).parent / "data"
START, END = dt.date(2025, 1, 2), dt.date(2026, 12, 11)  # the last date leaves 5 trading days for the result
URL = "https://efts.sec.gov/LATEST/search-index?"


def page(day, offset):
    q = urllib.parse.urlencode({"q": '"quarter"', "forms": "8-K", "dateRange": "custom", "startdt": day, "enddt": day, "from": offset})
    for wait in (1, 2, 4, 8, 15, 30, 60, 60, None):  # this feed often returns a passing 500
        try:
            req = urllib.request.Request(URL + q, headers={"User-Agent": "market-model/0.1 (research script)"})
            return json.load(urllib.request.urlopen(req, timeout=40))["hits"]
        except Exception:
            if wait is None:
                raise
            time.sleep(wait)


def parse(hit):
    s = hit["_source"]
    ticker = re.search(r"\(([A-Z]{1,5})[,)]", s["display_names"][0])
    if "2.02" not in (s.get("items") or []) or s["file_type"] not in ("EX-99.1", "EX-99") or not ticker:
        return None
    acc, name = hit["_id"].split(":")
    return {"id": acc, "ticker": ticker[1], "date": s["file_date"],
            "url": f"https://www.sec.gov/Archives/edgar/data/{int(s['ciks'][0])}/{acc.replace('-', '')}/{name}"}


def one_day(day):
    out = DATA / "days" / f"{day}.json"
    if out.exists():
        return
    rows, offset = {}, 0
    while True:
        hits = page(day, offset)
        for hit in hits["hits"]:
            row = parse(hit)
            if row:
                rows.setdefault(row["id"], row)
        offset += 100
        if offset >= min(hits["total"]["value"], 10_000) or not hits["hits"]:
            break
        time.sleep(0.3)
    out.write_text(json.dumps(list(rows.values())))


if __name__ == "__main__":
    (DATA / "days").mkdir(parents=True, exist_ok=True)
    days = [START + dt.timedelta(d) for d in range((END - START).days + 1)]
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(one_day, [d.isoformat() for d in days if d.weekday() < 5]))
    rows = [r for f in sorted((DATA / "days").glob("*.json")) for r in json.loads(f.read_text())]
    (DATA / "releases.json").write_text(json.dumps(rows))
    print(len(rows), "releases,", len({r["ticker"] for r in rows}), "tickers")
