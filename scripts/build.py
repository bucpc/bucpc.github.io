#!/usr/bin/env python3
"""Build the static site into _site/.

Reads site.yml and data/*.yml, checks them, and renders templates/.
Run locally with:  python scripts/build.py && python -m http.server -d _site
"""
from __future__ import annotations

import datetime as dt
import json
import shutil
import subprocess
import sys
from collections import OrderedDict
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "_site"
DATA = ROOT / "data"
PHOTOS = ROOT / "photos"
PHOTO_EXT = {".jpg", ".jpeg", ".png", ".webp"}
MAX_PHOTOS = 6

errors: list[str] = []
warnings: list[str] = []


def load_yaml(path: Path, default):
    if not path.exists():
        return default
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        errors.append(f"{path.relative_to(ROOT)}: not valid YAML. Check indentation near: {exc}")
        return default
    return default if value is None else value


def require(items, filename: str, fields: list[str]):
    """Check that each entry is a mapping and has the required fields."""
    if not isinstance(items, list):
        errors.append(f"{filename}: should be a list of entries (each starting with '- ').")
        return []
    good = []
    for i, item in enumerate(items, 1):
        if not isinstance(item, dict):
            errors.append(f"{filename}: entry #{i} is not a set of 'key: value' lines.")
            continue
        missing = [f for f in fields if item.get(f) in (None, "")]
        if missing:
            label = item.get("name") or item.get("id") or item.get("q") or f"entry #{i}"
            errors.append(f"{filename}: '{label}' is missing: {', '.join(missing)}")
            continue
        good.append(item)
    return good


def last_content_change() -> str:
    """Date of the last commit that changed human-edited content."""
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%cs", "--", "site.yml", "data/*.yml", "photos"],
            cwd=ROOT, capture_output=True, text=True, check=True,
        ).stdout.strip()
        if out:
            return out
    except (OSError, subprocess.CalledProcessError):
        pass
    return dt.date.today().isoformat()


def nice_date(value) -> str:
    if isinstance(value, (dt.date, dt.datetime)):
        return value.strftime("%b %-d, %Y")
    return str(value) if value else ""


def main() -> int:
    site = load_yaml(ROOT / "site.yml", {})
    competitions = require(load_yaml(DATA / "competitions.yml", []), "competitions.yml", ["id", "name", "year"])
    alumni = require(load_yaml(DATA / "alumni.yml", []), "alumni.yml", ["name", "class", "now", "as_of"])
    members = require(load_yaml(DATA / "members.yml", []), "members.yml", ["name"])
    for m in members:
        if not (m.get("codeforces") or m.get("atcoder")):
            errors.append(f"members.yml: '{m['name']}' needs a codeforces or atcoder handle (or both).")
    training = require(load_yaml(DATA / "training.yml", []), "training.yml", ["name", "url", "why"])
    clubs = require(load_yaml(DATA / "clubs.yml", []), "clubs.yml", ["name", "url", "what"])
    roadmap = require(load_yaml(DATA / "roadmap.yml", []), "roadmap.yml", ["title", "text"])
    faq = require(load_yaml(DATA / "faq.yml", []), "faq.yml", ["q", "a"])

    # ── Competitions ──────────────────────────────────────────
    seen_ids = set()
    for c in competitions:
        cid = str(c["id"])
        if cid != cid.lower() or " " in cid:
            errors.append(f"competitions.yml: id '{cid}' must be lowercase with dashes, no spaces.")
        if cid in seen_ids:
            errors.append(f"competitions.yml: id '{cid}' is used twice.")
        seen_ids.add(cid)
        folder = PHOTOS / cid
        c["photos"] = sorted(
            p.name for p in folder.iterdir() if p.suffix.lower() in PHOTO_EXT
        ) if folder.is_dir() else []
        if len(c["photos"]) > MAX_PHOTOS:
            warnings.append(f"photos/{cid}/ has {len(c['photos'])} photos; the plan is at most {MAX_PHOTOS}.")
        c["has_page"] = bool(c["photos"] or c.get("details") or c.get("teams"))
        c["date_label"] = nice_date(c.get("date"))
        c["sort_key"] = (int(c["year"]), str(c.get("date") or ""))

    if PHOTOS.is_dir():
        for folder in PHOTOS.iterdir():
            if folder.is_dir() and folder.name not in seen_ids:
                warnings.append(f"photos/{folder.name}/ doesn't match any competition id; it won't be shown.")

    competitions.sort(key=lambda c: c["sort_key"], reverse=True)
    by_year: "OrderedDict[int, list]" = OrderedDict()
    for c in competitions:
        by_year.setdefault(int(c["year"]), []).append(c)
    highlights = [c for c in competitions if c.get("highlight")][:3]

    alumni.sort(key=lambda a: (-int(a["class"]), str(a["name"]).lower()))

    for platform in ("codeforces", "atcoder"):
        handles = [str(m[platform]).lower() for m in members if m.get(platform)]
        dupes = {h for h in handles if handles.count(h) > 1}
        if dupes:
            errors.append(f"members.yml: {platform} handle listed twice: {', '.join(sorted(dupes))}")

    # ── Leaderboard (written by scripts/update_leaderboard.py) ──
    lb_path = DATA / "leaderboard.json"
    leaderboard = None
    if lb_path.exists():
        try:
            leaderboard = json.loads(lb_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            warnings.append("data/leaderboard.json is unreadable; leaderboard hidden until the next update.")
    top_n = int((site.get("leaderboard") or {}).get("show_top", 3))

    for w in warnings:
        print(f"::warning::{w}")
    if errors:
        print("\nThe site was NOT built. Please fix:\n", file=sys.stderr)
        for e in errors:
            print(f"  ✗ {e}", file=sys.stderr)
            print(f"::error::{e}")
        return 1

    # ── Render ────────────────────────────────────────────────
    env = Environment(
        loader=FileSystemLoader(ROOT / "templates"),
        autoescape=select_autoescape(["html"]),
        trim_blocks=True, lstrip_blocks=True,
    )
    common = dict(site=site, last_updated=last_content_change(), year=dt.date.today().year)

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "static", OUT / "static")
    if PHOTOS.is_dir():
        shutil.copytree(PHOTOS, OUT / "photos")
    (OUT / ".nojekyll").write_text("")

    index = env.get_template("index.html").render(
        **common, page_title=site.get("name"),
        highlights=highlights, by_year=by_year, alumni=alumni,
        training=training, clubs=clubs, roadmap=roadmap, faq=faq,
        leaderboard=leaderboard, top_n=top_n, member_count=len(members),
    )
    (OUT / "index.html").write_text(index, encoding="utf-8")

    page_tpl = env.get_template("competition.html")
    for c in competitions:
        if not c["has_page"]:
            continue
        d = OUT / "competitions" / c["id"]
        d.mkdir(parents=True)
        (d / "index.html").write_text(
            page_tpl.render(**common, page_title=f"{c['name']} {c['year']}", c=c), encoding="utf-8"
        )

    (OUT / "404.html").write_text(
        env.get_template("404.html").render(**common, page_title="Page not found"), encoding="utf-8"
    )
    pages = 2 + sum(c["has_page"] for c in competitions)
    print(f"Built {pages} pages into _site/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
