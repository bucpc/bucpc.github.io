#!/usr/bin/env python3
"""Shrink photos in photos/ so the repo stays small.

- Rotates according to the camera's orientation tag.
- Resizes to at most 1600 px on the long side, saves as JPEG (quality 82).
- Removes all metadata, including GPS location.
- Converts iPhone .heic photos and .png to .jpg.
Safe to run repeatedly: already-small JPEGs are left alone.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image, ImageOps

try:  # iPhone HEIC support
    from pillow_heif import register_heif_opener
    register_heif_opener()
except ImportError:
    pass

ROOT = Path(__file__).resolve().parent.parent
PHOTOS = ROOT / "photos"
MAX_SIDE = 1600
MAX_BYTES = 450_000
INPUT_EXT = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}


def needs_work(path: Path) -> bool:
    if path.suffix.lower() not in {".jpg", ".jpeg"}:
        return True
    if path.stat().st_size > MAX_BYTES:
        return True
    with Image.open(path) as im:
        return max(im.size) > MAX_SIDE or bool(im.getexif())


def process(path: Path) -> Path:
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im)
        im.thumbnail((MAX_SIDE, MAX_SIDE), Image.LANCZOS)
        im = im.convert("RGB")
        target = path.with_suffix(".jpg")
        im.save(target, "JPEG", quality=82, optimize=True, progressive=True)
    if target != path:
        path.unlink()
    return target


def main() -> int:
    if not PHOTOS.is_dir():
        return 0
    changed = 0
    for path in sorted(PHOTOS.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in INPUT_EXT:
            continue
        try:
            if needs_work(path):
                before = path.stat().st_size
                target = process(path)
                changed += 1
                print(f"{path.relative_to(ROOT)}: {before // 1024} KB → {target.relative_to(ROOT)} {target.stat().st_size // 1024} KB")
        except Exception as exc:  # a bad file shouldn't stop the site
            print(f"::warning::Could not process {path.relative_to(ROOT)}: {exc}")
    print(f"Photos resized: {changed}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
