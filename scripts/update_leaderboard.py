#!/usr/bin/env python3
"""Update data/leaderboard.json. Both boards use a rolling window
(site.yml: leaderboard.window_days, default 180).

  Most improved  Codeforces only. gain = current rating - rating at the start
                 of the window. Baseline = rating after the member's last
                 contest BEFORE the window; if none, rating after their FIRST
                 contest inside it.
  Grind Award    rated Codeforces contests + rated AtCoder contests, added up.
                 Ties: whoever competed most recently, then name.

If a site is down for a member, their last saved numbers for that site are
reused, so an outage never breaks the page.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path
from urllib.parse import quote

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "leaderboard.json"
CF_API = "https://codeforces.com/api/user.rating"
AC_URL = "https://atcoder.jp/users/{}/history/json"
DELAY_SECONDS = 2.1     # pause between any two requests
LABEL = {"cf": "Codeforces", "ac": "AtCoder"}

RANKS = [  # (minimum rating, title, css class)
    (3000, "legendary grandmaster", "r-gm"), (2600, "international grandmaster", "r-gm"),
    (2400, "grandmaster", "r-gm"), (2300, "international master", "r-master"),
    (2100, "master", "r-master"), (1900, "candidate master", "r-cm"),
    (1600, "expert", "r-expert"), (1400, "specialist", "r-specialist"),
    (1200, "pupil", "r-pupil"), (-10_000, "newbie", "r-newbie"),
]

_last_request = 0.0


def polite() -> None:
    global _last_request
    wait = DELAY_SECONDS - (time.monotonic() - _last_request)
    if wait > 0:
        time.sleep(wait)
    _last_request = time.monotonic()


def rank_for(rating: int) -> tuple[str, str]:
    for minimum, title, css in RANKS:
        if rating >= minimum:
            return title, css
    return "newbie", "r-newbie"


def window_start(today: dt.date, site: dict) -> tuple[int, dt.date]:
    days = int((site.get("leaderboard") or {}).get("window_days", 180))
    return days, today - dt.timedelta(days=days)


def day(ts: int) -> str:
    return dt.datetime.fromtimestamp(ts, tz=dt.timezone.utc).date().isoformat()


def cf_stats(history: list[dict], start_ts: int, handle: str = "") -> dict:
    before = [h for h in history if h["ratingUpdateTimeSeconds"] < start_ts]
    during = [h for h in history if h["ratingUpdateTimeSeconds"] >= start_ts]
    if not during:
        return {"contests": 0}
    baseline = before[-1]["newRating"] if before else during[0]["newRating"]
    current = during[-1]["newRating"]
    return {"delta": current - baseline, "rating": current, "baseline": baseline,
            "contests": len(during), "last": day(during[-1]["ratingUpdateTimeSeconds"])}


def ac_stats(history: list[dict], start_ts: int, handle: str = "") -> dict:
    count, last, unreadable = 0, 0, 0
    for h in history:
        if not h.get("IsRated"):
            continue
        try:
            ts = int(dt.datetime.fromisoformat(h["EndTime"]).timestamp())
        except (KeyError, ValueError, TypeError):
            unreadable += 1
            continue
        if ts >= start_ts:
            count += 1
            last = max(last, ts)
    if unreadable:
        print(f"::warning::AtCoder '{handle}': {unreadable} contest(s) had no readable EndTime and were skipped.")
    return {"contests": count, "last": day(last)} if count else {"contests": 0}


def fetch_cf(session: requests.Session, handle: str):
    """Returns (history, error); error is None, 'not_found' or 'unavailable'."""
    for attempt in range(3):
        try:
            body = session.get(CF_API, params={"handle": handle}, timeout=20).json()
        except (requests.RequestException, ValueError):
            time.sleep(5 * (attempt + 1))
            continue
        if body.get("status") == "OK":
            return body["result"], None
        if "not found" in body.get("comment", "").lower():
            return None, "not_found"
        time.sleep(5 * (attempt + 1))
    return None, "unavailable"


def fetch_ac(session: requests.Session, handle: str):
    for attempt in range(3):
        try:
            r = session.get(AC_URL.format(quote(handle, safe="")), timeout=20)
        except requests.RequestException:
            time.sleep(5 * (attempt + 1))
            continue
        if r.status_code == 404:
            return None, "not_found"
        if r.ok:
            try:
                data = r.json()
            except ValueError:
                data = None
            if isinstance(data, list):
                return data, None
        time.sleep(5 * (attempt + 1))
    return None, "unavailable"


def main() -> int:
    site = yaml.safe_load((ROOT / "site.yml").read_text()) or {}
    members = yaml.safe_load((ROOT / "data" / "members.yml").read_text()) or []
    members = [m for m in members
               if isinstance(m, dict) and (m.get("codeforces") or m.get("atcoder"))]

    days, start = window_start(dt.date.today(), site)
    start_ts = int(dt.datetime.combine(start, dt.time(), tzinfo=dt.timezone.utc).timestamp())

    saved: dict = {}
    if OUT.exists():
        try:
            saved = json.loads(OUT.read_text()).get("cache", {}) or {}
        except json.JSONDecodeError:
            pass
    cache: dict = {"cf": {}, "ac": {}}
    invalid: list[str] = []
    counts = {"ok": 0}

    session = requests.Session()
    session.headers["User-Agent"] = "bucpc-leaderboard (+https://bucpc.github.io)"

    def lookup(kind, handle, fetch, make):
        polite()
        history, err = fetch(session, handle)
        key = handle.lower()
        if err == "not_found":
            counts["ok"] += 1
            invalid.append(f"{LABEL[kind]}:{handle}")
            print(f"::warning::{LABEL[kind]} handle not found: '{handle}' (data/members.yml)")
            return None
        if err == "unavailable":
            old = (saved.get(kind) or {}).get(key)
            print(f"::warning::{LABEL[kind]} unavailable for '{handle}'; "
                  + ("using saved numbers." if old else "skipped."))
            if old:
                cache[kind][key] = old
            return old
        counts["ok"] += 1
        stats = make(history, start_ts, handle)
        cache[kind][key] = stats
        return stats

    entries, grind, unranked = [], [], []
    for m in members:
        cf_handle = str(m.get("codeforces") or "").strip()
        ac_handle = str(m.get("atcoder") or "").strip()
        name = str(m.get("name") or cf_handle or ac_handle)
        cf = lookup("cf", cf_handle, fetch_cf, cf_stats) if cf_handle else None
        ac = lookup("ac", ac_handle, fetch_ac, ac_stats) if ac_handle else None

        if cf is not None:
            if cf["contests"] > 0:
                title, css = rank_for(cf["rating"])
                entries.append({"handle": cf_handle, "name": name, "rank": title,
                                "rank_class": css, "delta": cf["delta"],
                                "rating": cf["rating"], "baseline": cf["baseline"],
                                "contests": cf["contests"]})
            else:
                unranked.append(cf_handle)

        cf_n = cf["contests"] if cf else 0
        ac_n = ac["contests"] if ac else 0
        if cf_n + ac_n > 0:
            last = max([s["last"] for s in (cf, ac) if s and s.get("last")] or [""])
            grind.append({"name": name, "contests": cf_n + ac_n,
                          "cf": cf_n, "ac": ac_n, "last": last})

    if members and counts["ok"] == 0:
        print("::warning::Neither site answered; keeping the previous leaderboard.")
        return 0

    entries.sort(key=lambda e: (-e["delta"], -e["contests"], e["handle"].lower()))
    # Python's sort is stable, so sort by the weakest tie-break first.
    grind.sort(key=lambda g: g["name"].lower())
    grind.sort(key=lambda g: g["last"], reverse=True)
    grind.sort(key=lambda g: g["contests"], reverse=True)

    result = {
        "window_days": days,
        "entries": entries,
        "grind": grind,
        "unranked": sorted(unranked, key=str.lower),
        "invalid_handles": invalid,
        "cache": cache,
    }

    if OUT.exists():
        try:
            if json.loads(OUT.read_text()) == result:
                print("Leaderboard unchanged.")
                return 0
        except json.JSONDecodeError:
            pass
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print(f"Leaderboard updated: {len(entries)} on Most improved, {len(grind)} on Grind Award, "
          f"{len(invalid)} invalid handle(s).")
    return 0


if __name__ == "__main__":
    sys.exit(main())