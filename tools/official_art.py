"""Replace the JPG art in pokemon/normal/ with PokéAPI's lossless official artwork.

pokemon/normal/<id>.jpg is the official artwork, heavily JPG-compressed. PokéAPI
has the same pictures as transparent PNGs, by the same ids (Pokédex numbers and
PokéAPI's 10xxx form ids). For each JPG, the PNG is downloaded and compared with
it, flattened on white and shrunk to 64x64. Only when they match is the JPG
replaced by <id>.png, so different art is never swapped in. Custom art (20xxx
and named files) is left alone. Manifest keys have no extension, so the bot
finds the PNG under the same key.

Usage: python3 tools/official_art.py
"""
import io
import os
import sys
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageChops, ImageStat

import manifest
from battle_sprites import fetch
from validate import ROOT

BASE = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/official-artwork"
DIR = os.path.join(ROOT, "pokemon", "normal")
WORKERS = 6
MAX_DIFF = 3.0  # mean per-channel difference (0-255) that still counts as the same art


def difference(png: Image.Image, jpg: Image.Image) -> float:
    flat = Image.new("RGBA", png.size, "white")
    flat.alpha_composite(png.convert("RGBA"))
    a = flat.convert("RGB").resize((64, 64), Image.Resampling.LANCZOS)
    b = jpg.convert("RGB").resize((64, 64), Image.Resampling.LANCZOS)
    return sum(ImageStat.Stat(ImageChops.difference(a, b)).mean) / 3


def replace(dex_id: str) -> tuple[str, str, str]:
    """(id, outcome, detail): outcome is replaced, missing or different."""
    url = f"{BASE}/{dex_id}.png"
    data = fetch(url)
    if data is None:
        return dex_id, "missing", url
    if not data.startswith(b"\x89PNG"):
        raise RuntimeError(f"{url} is not a PNG")
    jpg_path = os.path.join(DIR, f"{dex_id}.jpg")
    diff = difference(Image.open(io.BytesIO(data)), Image.open(jpg_path))
    if diff > MAX_DIFF:
        return dex_id, "different", f"{diff:.1f}"
    with open(os.path.join(DIR, f"{dex_id}.png"), "wb") as f:
        f.write(data)
    os.remove(jpg_path)
    return dex_id, "replaced", url


def main() -> int:
    ids = sorted((f[:-4] for f in os.listdir(DIR)
                  if f.endswith(".jpg") and f[:-4].isdigit() and int(f[:-4]) < 20000), key=int)
    results = {"replaced": [], "missing": [], "different": []}
    with ThreadPoolExecutor(WORKERS) as pool:
        for dex_id, outcome, detail in pool.map(replace, ids):
            results[outcome].append((dex_id, detail))

    manifest.main()
    if results["replaced"]:
        import json
        path = os.path.join(ROOT, "manifest.json")
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
        for dex_id, url in results["replaced"]:
            m["images"][f"pokemon/normal/{dex_id}"]["source"] = url
        with open(path, "w", encoding="utf-8") as f:
            json.dump(m, f, indent=1, ensure_ascii=False)
            f.write("\n")

    print(f"{len(results['replaced'])} replaced, {len(results['missing'])} not on PokéAPI, "
          f"{len(results['different'])} kept because the art differs")
    for dex_id, detail in results["different"]:
        print(f"  different: {dex_id} (diff {detail})")
    for dex_id, _ in results["missing"]:
        print(f"  missing: {dex_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
