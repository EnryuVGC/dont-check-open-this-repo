"""Update manifest.json from the image files on disk.

Adds new files, refreshes size and hash of changed ones, and drops entries whose file
was deleted (plus any legacy URLs that pointed at them). Existing `source` values and
the `legacy` map are kept.

Usage: python3 tools/manifest.py
"""
import hashlib
import json
import os

from validate import IMAGE_DIRS, ROOT, image_files


def main() -> None:
    path = os.path.join(ROOT, "manifest.json")
    manifest = {"version": 1, "images": {}, "legacy": {}}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            manifest = json.load(f)
    old = manifest["images"]

    images = {}
    for rel in sorted(image_files()):
        data = open(os.path.join(ROOT, rel), "rb").read()
        key = os.path.splitext(rel)[0]
        images[key] = {
            "path": rel,
            "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
            "source": old.get(key, {}).get("source", ""),
        }

    added = images.keys() - old.keys()
    removed = old.keys() - images.keys()
    manifest["images"] = images
    manifest["legacy"] = {u: k for u, k in sorted(manifest.get("legacy", {}).items()) if k in images}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"{len(images)} images ({len(added)} added, {len(removed)} removed) in {', '.join(IMAGE_DIRS)}")


if __name__ == "__main__":
    main()
