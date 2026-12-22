"""When to enter and when to exit, in New York time."""
import datetime as dt
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
HALF_DAYS = {"2025-07-03", "2025-11-28", "2025-12-24", "2026-11-27", "2026-12-24"}  # close at 13:00
DELAY, HOLD_AT_LEAST = dt.timedelta(minutes=2), dt.timedelta(minutes=60)


def close_of(day):
    return dt.datetime.combine(dt.date.fromisoformat(day), dt.time(13 if day in HALF_DAYS else 16), NY)


def schedule(accepted, days):
    """days: sorted trading days. Returns entry time, exit day and last finished trading day, or None if we cannot trade."""
    filed = dt.datetime.fromisoformat(accepted.replace("Z", "+00:00")).astimezone(NY)
    if filed.date().isoformat() not in days or not dt.time(4) <= filed.time() <= dt.time(19, 55):
        return None
    entry = filed + DELAY
    exits = [d for d in days if d >= filed.date().isoformat() and close_of(d) >= entry + HOLD_AT_LEAST]
    done = [d for d in days if d <= filed.date().isoformat() and close_of(d) <= entry]
    if not exits or not done:
        return None
    today = filed.date().isoformat()
    return {"enter": entry, "exit": exits[0], "last_day": done[-1],
            "open_now": dt.time(9, 30) <= entry.time() and entry < close_of(today)}
