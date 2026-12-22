"""Trains on the older half, scores the newer half once. See PLAN.md."""
import datetime as dt, gzip, json, pathlib, sys

import numpy as np
from scipy.stats import spearmanr
from sklearn.decomposition import TruncatedSVD
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import Ridge
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

DATA = pathlib.Path(__file__).parent / "data"
PRICE = ["ret1", "ret5", "ret20", "ret120", "vol20", "volume_jump", "log_dollar_volume"]
COST = 0.002  # each side of a long and short pair
CANDIDATES = [("ridge", a) for a in (10, 100, 1000, 10000)] + [("trees", leaf) for leaf in (50, 200)]


def split(rows):
    """Older half trains, newer half tests. A training trade must end before the first test filing."""
    dates = sorted(r["date"] for r in rows)
    cut = dates[len(dates) // 2]
    return [r for r in rows if r["exit"] < cut], [r for r in rows if r["date"] >= cut]


def build(kind, setting):
    if kind == "ridge":
        return make_pipeline(StandardScaler(), Ridge(alpha=setting))
    return HistGradientBoostingRegressor(max_iter=100, learning_rate=0.05, max_leaf_nodes=8, min_samples_leaf=setting, random_state=0)


def ranks(y):
    return (np.argsort(np.argsort(y)) + 0.5) / len(y) - 0.5


def fit_predict(train, test, columns, texts=None):
    """Chooses settings by date-ordered cross-validation inside the training half, then predicts the test half."""
    train = sorted(train, key=lambda r: r["date"])
    y = np.array([r["y"] for r in train])

    def tables(fit, other):
        a, b = (np.array([[r[c] for c in columns] for r in part], float) for part in (fit, other))
        middle = np.nanmedian(a, axis=0)
        a, b = (np.where(np.isnan(x), middle, x) for x in (a, b))
        if texts:
            words = make_pipeline(TfidfVectorizer(max_features=5000, min_df=min(20, len(fit) // 10), sublinear_tf=True, token_pattern=r"[a-z]{3,}"), TruncatedSVD(50, random_state=0))
            a = np.hstack([a, words.fit_transform(texts[r["id"]] for r in fit)])
            b = np.hstack([b, words.transform(texts[r["id"]] for r in other)])
        return a, b

    scores = {c: [] for c in CANDIDATES}
    for older, newer in TimeSeriesSplit(4).split(train):
        first = train[newer[0]]["date"]
        older = [i for i in older if train[i]["exit"] < first]
        a, b = tables([train[i] for i in older], [train[i] for i in newer])
        for c in CANDIDATES:
            scores[c].append(np.nan_to_num(spearmanr(build(*c).fit(a, ranks(y[older])).predict(b), y[newer]).statistic))
    best = max(CANDIDATES, key=lambda c: np.mean(scores[c]))
    a, b = tables(train, test)
    return build(*best).fit(a, ranks(y)).predict(b), best, float(np.mean(scores[best]))


def spread(prediction, y, cost):
    order, n = np.argsort(prediction), len(y) // 5
    top, bottom = order[-n:], order[:n]
    return y[top].mean() - y[bottom].mean() - cost[top].mean() - cost[bottom].mean()


def ranges(test, predictions, draws=2000):
    """95% ranges that redraw whole filing weeks, for each model and for each model minus prices alone."""
    y, cost = np.array([r["y"] for r in test]), np.array([r.get("cost", COST) for r in test])
    weeks = {}
    for i, r in enumerate(test):
        weeks.setdefault(dt.date.fromisoformat(r["date"]).isocalendar()[:2], []).append(i)
    weeks, rng, out = [np.array(w) for w in weeks.values()], np.random.default_rng(1606), {k: [] for k in predictions}
    for _ in range(draws):
        i = np.concatenate([weeks[k] for k in rng.integers(len(weeks), size=len(weeks))])
        for name, p in predictions.items():
            out[name].append((spearmanr(p[i], y[i]).statistic, spread(p[i], y[i], cost[i])))
    out = {k: np.array(v) for k, v in out.items()}
    pct = lambda x: [round(float(v), 4) for v in np.percentile(x, [2.5, 97.5])]
    report = {}
    for name, p in predictions.items():
        report[name] = {"rank_corr": round(float(spearmanr(p, y).statistic), 4), "rank_corr_95": pct(out[name][:, 0]),
                        "top_minus_bottom": round(float(spread(p, y, cost)), 4), "top_minus_bottom_95": pct(out[name][:, 1])}
        if name != "prices":
            report[name]["gain_over_prices"] = round(report[name]["rank_corr"] - float(spearmanr(predictions["prices"], y).statistic), 4)
            report[name]["gain_95"] = pct(out[name][:, 0] - out["prices"][:, 0])
    return report


def evaluate(rows, texts, questions):
    train, test = split(rows)
    asked = [q for q in questions if q != "direct_guess"]
    predictions, chosen = {}, {}
    for name, columns, words in (("prices", PRICE, None), ("prices+words", PRICE, texts), ("prices+jev", PRICE + asked, None)):
        predictions[name], best, cv = fit_predict(train, test, columns, words)
        chosen[name] = {"setting": best, "training_score": round(cv, 4)}
    predictions["jev guess alone"] = np.array([r["direct_guess"] for r in test])
    return {"train": len(train), "test": len(test), "test_from": test[0]["date"], "test_to": test[-1]["date"],
            "chosen": chosen, "models": ranges(test, predictions)}


def load():
    from prices import load as bars
    from trade import result
    spy, rows, texts = bars("SPY"), [], {}
    for r in json.loads((DATA / "sample.json").read_text()):
        answers = DATA / "jev" / f"{r['id']}.json"
        if answers.exists():
            r |= json.loads(answers.read_text())["answers"]
            r["log_dollar_volume"], r["y"] = float(np.log(r["dollar_volume"])), result(bars(r["ticker"]), spy, r["date"])
            rows.append(r)
            texts[r["id"]] = gzip.decompress((DATA / "text" / f"{r['id']}.gz").read_bytes()).decode().lower()
    return sorted(rows, key=lambda r: r["date"]), texts


if __name__ == "__main__":
    out = pathlib.Path(__file__).parent / "results.json"
    if out.exists() and "--again" not in sys.argv:
        sys.exit("The test half was already scored. Read results.json, or pass --again and report it as a later run.")
    rows, texts = load()
    report = evaluate(rows, texts, json.loads((DATA.parent / "questions.json").read_text()))
    out.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
