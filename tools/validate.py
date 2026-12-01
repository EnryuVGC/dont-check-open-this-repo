"""Check the repository against the rules in README.md. Exit code 1 on any problem.

Usage: python3 tools/validate.py
"""
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IMAGE_DIRS = ("pokemon", "skins", "guess", "items", "gyms", "league", "badges", "cards", "battle", "raids", "events", "ui", "icons", "trainers")
PATH_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*(?:/[a-z0-9]+(?:-[a-z0-9]+)*)*\.(png|jpg|webp|gif)")
MAX_BYTES = 20_000_000
MAGIC = {"png": (b"\x89PNG",), "jpg": (b"\xff\xd8",), "gif": (b"GIF87a", b"GIF89a"), "webp": (b"RIFF",)}


def image_files() -> set[str]:
    found = set()
    for top in IMAGE_DIRS:
        for dirpath, _, names in os.walk(os.path.join(ROOT, top)):
            for name in names:
                found.add(os.path.relpath(os.path.join(dirpath, name), ROOT).replace(os.sep, "/"))
    return found


def main() -> int:
    problems = []
    with open(os.path.join(ROOT, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    images = manifest.get("images", {})

    on_disk = image_files()
    listed = {e["path"] for e in images.values()}
    problems += [f"not in manifest: {p}" for p in sorted(on_disk - listed)]
    problems += [f"bad name: {p}" for p in sorted(on_disk - listed)
                 if not PATH_RE.fullmatch(p) or re.search(r"(^|/)0\d", p)]
    problems += [f"listed but missing: {p}" for p in sorted(listed - on_disk)]

    for key, entry in images.items():
        path = entry["path"]
        if os.path.splitext(path)[0] != key:
            problems.append(f"key and path disagree: {key} -> {path}")
        if not PATH_RE.fullmatch(path) or re.search(r"(^|/)0\d", path):
            problems.append(f"bad name: {path}")
        full = os.path.join(ROOT, path)
        if not os.path.exists(full):
            continue
        data = open(full, "rb").read()
        if len(data) > MAX_BYTES:
            problems.append(f"over {MAX_BYTES // 1_000_000} MB: {path}")
        if len(data) != entry["bytes"] or hashlib.sha256(data).hexdigest() != entry["sha256"]:
            problems.append(f"size or hash out of date (run tools/manifest.py): {path}")
        ext = path.rsplit(".", 1)[1]
        if not data.startswith(MAGIC[ext]):
            problems.append(f"content is not {ext}: {path}")

    problems += [f"legacy url points to unknown key: {url} -> {key}"
                 for url, key in manifest.get("legacy", {}).items() if key not in images]

    for p in problems:
        print(p)
    print(f"{len(images)} images, {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
