"""Looks up the SEC acceptance time of each sampled release. Set SEC_CONTACT to a name and email first, as SEC asks."""
import json, os, re, sys, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

from prices import DATA

RATE = 6
lock, next_slot = threading.Lock(), [0.0]


def get(name):
    for wait in (3, 15, 60, None):
        with lock:
            slot = max(time.monotonic(), next_slot[0])
            next_slot[0] = slot + 1 / RATE
        time.sleep(max(0, slot - time.monotonic()))
        try:
            req = urllib.request.Request("https://data.sec.gov/submissions/" + name, headers={"User-Agent": os.environ["SEC_CONTACT"]})
            return json.load(urllib.request.urlopen(req, timeout=40))
        except Exception:
            if wait is None:
                raise
            time.sleep(wait)


def pick(table, wanted):
    return {a: t for a, t in zip(table["accessionNumber"], table["acceptanceDateTime"]) if a in wanted}


def company(item, folder):
    cik, wanted = item  # wanted is {release id: filing date}
    out = folder / f"{cik}.json"
    if out.exists():
        return
    try:
        page = get(f"CIK{cik:010d}.json")
        found = pick(page["filings"]["recent"], wanted)
        for older in page["filings"]["files"]:
            if any(older["filingFrom"] <= d <= older["filingTo"] for a, d in wanted.items() if a not in found):
                found |= pick(get(older["name"]), wanted)
        out.write_text(json.dumps(found))
    except Exception as e:
        print("failed", cik, e, flush=True)


def main(sample, name=""):
    folder, companies = DATA / f"times{name}", {}
    folder.mkdir(exist_ok=True)
    for r in sample:
        companies.setdefault(int(re.search(r"/data/(\d+)/", r["url"])[1]), {})[r["id"]] = r["date"]
    with ThreadPoolExecutor(6) as pool:
        for n, _ in enumerate(pool.map(lambda c: company(c, folder), companies.items()), 1):
            if n % 500 == 0:
                print(f"{n} of {len(companies)} companies", flush=True)
    times = {}
    for f in folder.glob("*.json"):
        times |= json.loads(f.read_text())
    (DATA / f"times{name}.json").write_text(json.dumps(times))
    print(f"{len(times)} of {len(sample)} release times saved")
    return times


if __name__ == "__main__":
    if not os.environ.get("SEC_CONTACT"):
        sys.exit("Set SEC_CONTACT first.")
    main(json.loads((DATA / "sample.json").read_text()))
