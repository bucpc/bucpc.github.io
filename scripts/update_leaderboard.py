#!/usr/bin/env python3
"""Update data/leaderboard.json: "most improved this semester" on Codeforces.

Runs daily from GitHub Actions. For each handle in data/members.yml it fetches
the public rating history (no API key needed) and computes:

    gain = current rating − rating at the start of the semester

Rules
- Only members with at least one rated contest this semester are ranked.
- Baseline = the rating after the member's last contest BEFORE the semester.
- If the member had never competed before the semester, the baseline is the
  rating after their FIRST contest this semester (so a brand-new account's
  jump from 0 doesn't count as "improvement").
- Ties: more contests this semester first, then handle alphabetically.

If Codeforces is down, the previous leaderboard is kept and the run still
succeeds, so a Codeforces outage never breaks the website.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "leaderboard.json"
API = "https://codeforces.com/api/user.rating"
DELAY_SECONDS = 2.1          # Codeforces allows about 1 request every 2 seconds

RANKS = [  # (minimum rating, title, css class)
    (3000, "legendary grandmaster", "r-gm"), (2600, "international grandmaster", "r-gm"),
    (2400, "grandmaster", "r-gm"), (2300, "international master", "r-master"),
    (2100, "master", "r-master"), (1900, "candidate master", "r-cm"),
    (1600, "expert", "r-expert"), (1400, "specialist", "r-specialist"),
    (1200, "pupil", "r-pupil"), (-10_000, "newbie", "r-newbie"),
]


def rank_for(rating: int) -> tuple[str, str]:
    for minimum, title, css in RANKS:
        if rating >= minimum:
            return title, css
    return "newbie", "r-newbie"


def current_semester(today: dt.date, site: dict) -> tuple[str, dt.date]:
    """Spring: Jan–May, Summer: Jun–Aug, Fall: Sep–Dec. site.yml can override."""
    if site.get("semester_start"):
        start = site["semester_start"]
        if isinstance(start, str):
            start = dt.date.fromisoformat(start)
        return str(site.get("semester_name") or f"semester starting {start}"), start
    if today.month <= 5:
        return f"Spring {today.year}", dt.date(today.year, 1, 1)
    if today.month <= 8:
        return f"Summer {today.year}", dt.date(today.year, 6, 1)
    return f"Fall {today.year}", dt.date(today.year, 9, 1)


def score(history: list[dict], start_ts: int) -> dict | None:
    """Compute the semester gain from a Codeforces rating history."""
    before = [h for h in history if h["ratingUpdateTimeSeconds"] < start_ts]
    during = [h for h in history if h["ratingUpdateTimeSeconds"] >= start_ts]
    if not during:
        return None
    baseline = before[-1]["newRating"] if before else during[0]["newRating"]
    current = during[-1]["newRating"]
    return {"delta": current - baseline, "rating": current, "baseline": baseline, "contests": len(during)}


def fetch_history(session: requests.Session, handle: str):
    """Returns (history, error). error is 'not_found', 'unavailable', or None."""
    for attempt in range(3):
        try:
            r = session.get(API, params={"handle": handle}, timeout=20)
            body = r.json()
        except (requests.RequestException, ValueError):
            time.sleep(5 * (attempt + 1))
            continue
        if body.get("status") == "OK":
            return body["result"], None
        comment = body.get("comment", "")
        if "not found" in comment.lower():
            return None, "not_found"
        time.sleep(5 * (attempt + 1))   # rate limited or temporary failure
    return None, "unavailable"


def main() -> int:
    site = yaml.safe_load((ROOT / "site.yml").read_text()) or {}
    members = yaml.safe_load((ROOT / "data" / "members.yml").read_text()) or []
    members = [m for m in members if isinstance(m, dict) and m.get("codeforces")]

    semester, start = current_semester(dt.date.today(), site)
    start_ts = int(dt.datetime.combine(start, dt.time(), tzinfo=dt.timezone.utc).timestamp())

    session = requests.Session()
    session.headers["User-Agent"] = "bucpc-leaderboard (+https://bucpc.github.io)"
    entries, unranked, invalid, unavailable = [], [], [], 0

    for i, m in enumerate(members):
        handle = str(m["codeforces"]).strip()
        if i:
            time.sleep(DELAY_SECONDS)
        history, err = fetch_history(session, handle)
        if err == "not_found":
            invalid.append(handle)
            print(f"::warning::Codeforces handle not found: '{handle}' (data/members.yml)")
            continue
        if err:
            unavailable += 1
            continue
        s = score(history, start_ts)
        if s is None:
            unranked.append(handle)
            continue
        title, css = rank_for(s["rating"])
        entries.append({"handle": handle, "name": m.get("name", handle), "rank": title, "rank_class": css, **s})

    if members and unavailable == len(members):
        print("::warning::Codeforces API unavailable; keeping the previous leaderboard.")
        return 0

    entries.sort(key=lambda e: (-e["delta"], -e["contests"], e["handle"].lower()))
    result = {
        "semester": semester,
        "start": start.isoformat(),
        "entries": entries,
        "unranked": sorted(unranked, key=str.lower),
        "invalid_handles": invalid,
    }

    # Only rewrite the file when something changed, so the repo history stays clean.
    if OUT.exists():
        try:
            if json.loads(OUT.read_text()) == result:
                print("Leaderboard unchanged.")
                return 0
        except json.JSONDecodeError:
            pass
    OUT.write_text(json.dumps(result, indent=2) + "\n")
    print(f"Leaderboard updated: {len(entries)} ranked, {len(unranked)} unranked, {len(invalid)} invalid.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
