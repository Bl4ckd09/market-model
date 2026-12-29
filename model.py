"""Uses the original date boundary and prior entry days for signal thresholds. See PLAN.md."""
import datetime as dt, gzip, json, pathlib, sys

import numpy as np
from scipy.stats import spearmanr
from prices import CONFIRM_FROM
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
    """Use the original test boundary even if a filter changes the sample."""
    cut = CONFIRM_FROM
    return ([r for r in rows if r["date"] < cut and r["exit"] < cut and r.get("y", 0) is not None],
            [r for r in rows if r["date"] >= cut])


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


def positions(days, scores):
    """Freeze each entry day's decisions using only strictly earlier days."""
    scores = np.asarray(scores, float)
    if scores.shape != (len(days),) or not np.isfinite(scores).all():
        raise ValueError("expected one finite score per entry")
    groups = {}
    for i, day in enumerate(days):
        groups.setdefault(day, []).append(i)
    side = np.zeros(len(days), dtype=np.int8)
    history = []
    for day in sorted(groups):
        idx = groups[day]
        if len(history) >= 5:
            lo, hi = np.quantile(history, [.2, .8])
            side[idx] = np.where(scores[idx] > hi, 1, np.where(scores[idx] < lo, -1, 0))
        history.extend(scores[idx])
    return side


def spread(scores, y, cost, *, frozen=False):
    """For a single simultaneous cohort, or an already frozen sequence of sides."""
    if frozen:
        top, bottom = scores == 1, scores == -1
    else:
        lo, hi = np.quantile(scores, [.2, .8])
        top, bottom = scores > hi, scores < lo
    if not top.any() or not bottom.any() or not np.isfinite(y[top | bottom]).all():
        return None
    return float(y[top].mean() - y[bottom].mean() - cost[top].mean() - cost[bottom].mean())


def ranges(test, predictions, draws=2000):
    """Resample whole weeks with decisions fixed before the first draw."""
    y = np.array([r["y"] for r in test], float)
    cost = np.array([r.get("cost", COST) for r in test])
    days = [r.get("entry", r["date"]) for r in test]
    sides = {k: positions(days, p) for k, p in predictions.items()}
    weeks = {}
    for i, row in enumerate(test):
        weeks.setdefault(dt.date.fromisoformat(row["date"]).isocalendar()[:2], []).append(i)
    weeks = [np.array(w) for w in weeks.values()]
    rng = np.random.default_rng(1606)

    def measure(name, idx):
        observed = idx[np.isfinite(y[idx])]
        p = predictions[name][observed]
        rank = None
        if len(p) > 1 and np.ptp(p) and np.ptp(y[observed]):
            rank = float(spearmanr(p, y[observed]).statistic)
        return rank, spread(sides[name][idx], y[idx], cost[idx], frozen=True)

    out = {k: [] for k in predictions}
    for _ in range(draws):
        idx = np.concatenate([weeks[k] for k in rng.integers(len(weeks), size=len(weeks))])
        for name in predictions:
            out[name].append(measure(name, idx))
    out = {k: np.array(v, float) for k, v in out.items()}

    def pct(values):
        if not np.isfinite(values).all():
            return None
        return [round(float(v), 4) for v in np.percentile(values, [2.5, 97.5])]

    point = {name: measure(name, np.arange(len(test))) for name in predictions}
    report = {}
    for name, (rank, net) in point.items():
        side = sides[name]
        report[name] = {
            "rank_corr": None if rank is None else round(rank, 4),
            "rank_corr_95": pct(out[name][:, 0]),
            "top_minus_bottom": None if net is None else round(net, 4),
            "top_minus_bottom_95": None if net is None else pct(out[name][:, 1]),
            "valid_spread_draws": int(np.isfinite(out[name][:, 1]).sum()),
            "long_count": int((side == 1).sum()), "short_count": int((side == -1).sum()),
            "missing_outcomes": int((~np.isfinite(y)).sum()),
        }
        if name != "prices":
            base = point["prices"][0]
            report[name]["gain_over_prices"] = None if None in (rank, base) else round(rank - base, 4)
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
    return {"method": "prior_entry_days_v1", "cutoff": CONFIRM_FROM,
            "train": len(train), "test": len(test), "test_from": test[0]["date"], "test_to": test[-1]["date"],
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
