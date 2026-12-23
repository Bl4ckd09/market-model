"""Downloads the sampled releases from sec.gov as plain text. Set SEC_CONTACT to a name and email first, as SEC asks."""
import gzip, html, json, os, pathlib, re, sys, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor

DATA = pathlib.Path(__file__).parent / "data"
RATE = 6  # requests a second. SEC allows 10
lock, next_slot = threading.Lock(), [0.0]


def text_of(page):
    page = re.sub(r"(?is)<(script|style).*?</\1>", " ", page)
    page = re.sub(r"(?i)</(p|div|tr|li)>|<br[^>]*>", "\n", page)
    page = re.sub(r"[ \t\xa0]+", " ", html.unescape(re.sub(r"<[^>]+>", " ", page)))
    return re.sub(r"\s*\n\s*", "\n", page).strip()


def get(row):
    out = DATA / "text" / f"{row['id']}.gz"
    if out.exists():
        return True
    for wait in (3, 15, 60, None):
        with lock:
            slot = max(time.monotonic(), next_slot[0])
            next_slot[0] = slot + 1 / RATE
        time.sleep(max(0, slot - time.monotonic()))
        try:
            req = urllib.request.Request(row["url"], headers={"User-Agent": os.environ["SEC_CONTACT"]})
            page = urllib.request.urlopen(req, timeout=40).read().decode("utf8", "replace")
            out.write_bytes(gzip.compress(text_of(page).encode()))
            return True
        except Exception as e:
            if wait is None:
                print("failed", row["ticker"], row["date"], e, flush=True)
                return False
            time.sleep(wait)


def main(rows):
    (DATA / "text").mkdir(parents=True, exist_ok=True)
    ok = 0
    with ThreadPoolExecutor(6) as pool:
        for n, good in enumerate(pool.map(get, rows), 1):
            ok += good
            if n % 500 == 0:
                print(f"{n} of {len(rows)}", flush=True)
    print(f"{ok} of {len(rows)} releases saved")


if __name__ == "__main__":
    if not os.environ.get("SEC_CONTACT"):
        sys.exit("Set SEC_CONTACT first.")
    main(json.loads((DATA / "sample.json").read_text()))
