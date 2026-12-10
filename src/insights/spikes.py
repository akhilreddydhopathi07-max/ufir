"""P19 item 7: spike alerts. Design: reports/testdata/designs/spike_alerts.md.
More cases of one offence type at one station in the last 28 days than its own previous 26 weeks would lead one to expect.
There is no record of which rises were real, so there is no precision figure: the alert is a prompt to look, nothing more."""
from __future__ import annotations

import datetime as dt
import math
from collections import defaultdict

from .data import Case

A_GRID = (0.01, 0.005, 0.001)
WINDOW, BASE, MIN_OBS = 28, 182, 5
NOTE = "more cases were recorded than usual; this may be a drive, a backlog entered late, or a real rise"


def poisson_tail(k: int, mean: float) -> float:
    """P(X >= k) for a Poisson count with this mean."""
    if k <= 0:
        return 1.0
    if mean <= 0:
        return 0.0
    term = math.exp(-mean)
    cdf = term
    for i in range(1, k):
        term *= mean / i
        cdf += term
    return max(0.0, 1.0 - cdf)


def series(cases: list[Case]) -> dict:
    by = defaultdict(list)
    for c in cases:
        by[(c.station_code, c.nature)].append(c.date)
    return {k: sorted(v) for k, v in by.items()}


def check(dates: list[dt.date], as_of: dt.date, alpha: float) -> dict | None:
    obs = sum(1 for d in dates if 0 <= (as_of - d).days < WINDOW)
    base = sum(1 for d in dates if WINDOW <= (as_of - d).days < WINDOW + BASE)
    exp = base * WINDOW / BASE
    if obs < MIN_OBS:
        return None
    p = poisson_tail(obs, exp) if exp > 0 else 0.0
    return {"observed": obs, "expected": round(exp, 2), "p": p} if p < alpha else None


def mondays(first: dt.date, last: dt.date) -> list[dt.date]:
    d = first + dt.timedelta(days=(7 - first.weekday()) % 7)
    out = []
    while d <= last:
        out.append(d)
        d += dt.timedelta(days=7)
    return out


def starts(cases: list[Case], days: list[dt.date], alpha: float) -> list[dict]:
    """Alert starts: an alert on a Monday with none the Monday before, per station and offence type."""
    out = []
    for (station, nature), dates in series(cases).items():
        prev = False
        for d in days:
            a = check(dates, d, alpha)
            if a and not prev:
                after = sum(1 for x in dates if 0 <= (x - d).days < WINDOW)
                out.append({"station_code": station, "nature": nature, "date": d.isoformat(), **a, "next_28_days": after, "stayed_above": int(after > a["expected"])})
            prev = bool(a)
    return sorted(out, key=lambda r: (r["date"], r["station_code"], r["nature"]))


def tally(cases: list[Case], days: list[dt.date], alpha: float, complete_until: dt.date | None = None) -> dict:
    st = starts(cases, days, alpha)
    n_st = len({c.station_code for c in cases})
    quarters = max(1e-9, len(days) / 13.0)
    done = [s for s in st if complete_until is None or dt.date.fromisoformat(s["date"]) + dt.timedelta(days=WINDOW) <= complete_until]
    return {"alpha": alpha, "mondays": len(days), "alert_starts": len(st), "stations": n_st, "starts_per_station_per_quarter": round(len(st) / n_st / quarters, 2),
            "station_type_pairs_with_a_start": len({(s["station_code"], s["nature"]) for s in st}),
            "starts_with_28_days_of_follow_up": len(done), "of_those_next_28_days_stayed_above_expected": sum(s["stayed_above"] for s in done)}


def choose(results: list[dict]) -> dict:
    """The largest alpha with no more than one alert start per station per quarter on 2025."""
    ok = [r for r in results if r["starts_per_station_per_quarter"] <= 1.0]
    return max(ok, key=lambda r: r["alpha"]) if ok else min(results, key=lambda r: r["alpha"])


def current(cases: list[Case], as_of: dt.date, alpha: float) -> list[dict]:
    out = []
    for (station, nature), dates in series(cases).items():
        a = check(dates, as_of, alpha)
        if a:
            out.append({"station_code": station, "nature": nature, "as_of": as_of.isoformat(), "observed": a["observed"], "expected": a["expected"]})
    return sorted(out, key=lambda r: (-r["observed"], r["station_code"]))
