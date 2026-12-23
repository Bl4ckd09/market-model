"""The confirmation in PLAN-CONFIRM.md. "fetch" downloads everything it needs, "score" scores it once."""
import json, os, pathlib, sys
from concurrent.futures import ThreadPoolExecutor

import download, fast, quotes, times
from model import split
from prices import DATA

NAME = "-confirm"

if __name__ == "__main__":
    out = pathlib.Path(__file__).parent / "results-confirm.json"
    if sys.argv[1:] == ["fetch"]:
        if not os.environ.get("SEC_CONTACT"):
            sys.exit("Set SEC_CONTACT first.")
        quotes.login()
        sample = json.loads((DATA / f"sample{NAME}.json").read_text())
        accepted = times.main(sample, NAME)
        with ThreadPoolExecutor(2) as pool:  # SEC and Alpaca have separate limits
            jobs = [pool.submit(download.main, sample), pool.submit(quotes.main, sample, accepted, NAME)]
            for job in jobs:
                job.result()
        print("ALL DONE")
    elif sys.argv[1:] in (["check"], ["score"]):
        if out.exists():
            sys.exit("Already scored. Read results-confirm.json.")
        train, _ = split(fast.load()[0])
        test, dropped = fast.load(NAME)
        assert not {r["id"] for r in test} & {r["id"] for r in json.loads((DATA / "sample.json").read_text())}
        last = max(r["exit"] for r in train)
        dropped["filed before the last training trade ended"] = sum(r["date"] <= last for r in test)
        test = [r for r in test if r["date"] > last]
        print(len(train), "train", len(test), "test, left out:", dropped)
        if sys.argv[1] == "score":
            report = {"left_out": dropped} | fast.evaluate(train, test, json.loads((DATA.parent / "questions.json").read_text()))
            out.write_text(json.dumps(report, indent=2) + "\n")
            print(json.dumps(report, indent=2))
    else:
        sys.exit("Use: confirm.py fetch, check or score")
