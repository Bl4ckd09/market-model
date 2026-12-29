"""Added after the final test, as an explanation only. Do Jev's answers match the price move when the news came out?"""
import bisect, json

import numpy as np
from scipy.stats import spearmanr

from model import DATA, load
from prices import load as bars

if __name__ == "__main__":
    rows, _ = load()
    rows = [r for r in rows if r["y"] is not None]
    spy, news, later = bars("SPY"), [], []
    for r in rows:
        b = bars(r["ticker"])
        i, m = (bisect.bisect_left([x[0] for x in s], r["entry"]) for s in (b, spy))
        # from the close before the filing date to the open we buy at
        k, n = (bisect.bisect_left([x[0] for x in s], r["date"]) - 1 for s in (b, spy))
        news.append(b[i][1] / b[k][2] - spy[m][1] / spy[n][2])
        end = next(x[2] for x in b if x[0] == r["exit"])
        market = next(x[2] for x in spy if x[0] == r["exit"])
        later.append(end / b[i][1] - market / spy[m][1])
    news, later = np.array(news), np.array(later)
    assert np.allclose(later, [r["y"] for r in rows])  # a second calculation of the result
    print(f"{'question':20} {'news move':>9} {'next 5 days':>11}   average news move if yes / no")
    for q in json.loads((DATA.parent / "questions.json").read_text()):
        a = np.array([r[q] for r in rows])
        yes, no = news[a >= np.quantile(a, 0.8)], news[a < np.quantile(a, 0.8)]
        print(f"{q:20} {spearmanr(a, news).statistic:9.3f} {spearmanr(a, later).statistic:11.3f}   {yes.mean():+.2%} / {no.mean():+.2%}")
    print("one side of 95% noise is about", round(1.96 / len(rows) ** 0.5, 3))
