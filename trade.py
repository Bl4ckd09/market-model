"""What was known before the trade, and what the trade earned. Bars are [date, open, close, raw close, volume]."""
import bisect, math, statistics

HOLD = 5  # trading days, entry day included


def _entry(bars, filed):
    return bisect.bisect_right([b[0] for b in bars], filed)  # first trading day after the filing date


def _back(bars, i, n):
    """Return over the n trading days that end the day before entry."""
    return bars[i - 1][2] / bars[i - 1 - n][2] - 1 if i - 1 - n >= 0 else None


def features(bars, spy, filed):
    i, m = _entry(bars, filed), _entry(spy, filed)
    if i < 22 or i + HOLD > len(bars) or m + HOLD > len(spy) or bars[i][0] != spy[m][0] or bars[i + HOLD - 1][0] != spy[m + HOLD - 1][0]:
        return None
    moves = [math.log(bars[k][2] / bars[k - 1][2]) for k in range(i - 21, i - 1)]
    out = {"entry": bars[i][0], "exit": bars[i + HOLD - 1][0], "price": bars[i - 1][3],
           "dollar_volume": statistics.median(b[3] * b[4] for b in bars[i - 20:i]),
           "vol20": statistics.pstdev(moves),
           "volume_jump": math.log((bars[i - 1][4] + 1) / (statistics.median(b[4] for b in bars[i - 21:i - 1]) + 1))}
    for n in (1, 5, 20, 120):
        mine, market = _back(bars, i, n), _back(spy, m, n)
        out[f"ret{n}"] = None if mine is None else mine - market
    return out


def result(bars, spy, filed):
    """Stock return minus SPY return, from the entry open to the close four trading days later."""
    i, m = _entry(bars, filed), _entry(spy, filed)
    return bars[i + HOLD - 1][2] / bars[i][1] - spy[m + HOLD - 1][2] / spy[m][1]
