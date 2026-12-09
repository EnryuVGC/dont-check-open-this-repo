"""Download Pokémon HOME 3D renders into pokemon/home/normal/ and pokemon/home/shiny/.

The trainer card shows the player's team as HOME renders. PokéAPI's renders are
512x512, far bigger than a team tile, so each one is shrunk to 256x256 with
Lanczos (transparency kept) before it is saved as <id>.png.

Ids follow tools/home_art.py: an official id is PokéAPI's own, the bot's own
form ids (20000+) map to PokéAPI's species-form names. Files already present
are skipped, so the tool can be stopped and run again. A form with no render
(a Pikachu that can't be shiny) is reported.

Usage: python3 tools/home_models.py <bot pokedex.json>
"""
from __future__ import annotations

import io
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

import manifest
from battle_sprites import fetch
from home_art import BASE, SKIP, home_name
from validate import ROOT

SIZE = 256
WORKERS = 8
VARIANTS = ("normal", "shiny")


def folder(variant: str) -> str:
    return os.path.join(ROOT, "pokemon", "home", variant)


def download(job: tuple[str, str, str]) -> tuple[str, str, str | None]:
    """(variant, id, source URL or None if there's no render)."""
    variant, dex_id, name = job
    url = f"{BASE}/{'shiny/' if variant == 'shiny' else ''}{name}.png"
    data = fetch(url)
    if data is None:
        return variant, dex_id, None
    if not data.startswith(b"\x89PNG"):
        raise RuntimeError(f"{url} is not a PNG")
    img = Image.open(io.BytesIO(data)).convert("RGBA")
    if img.size != (SIZE, SIZE):
        img = img.resize((SIZE, SIZE), Image.LANCZOS)
    dest = os.path.join(folder(variant), f"{dex_id}.png")
    tmp = dest + ".part"
    img.save(tmp, "PNG", optimize=True)
    os.replace(tmp, dest)
    return variant, dex_id, url


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__.strip().splitlines()[-1])
        return 2
    with open(sys.argv[1], encoding="utf-8") as f:
        pokedex = json.load(f)
    for variant in VARIANTS:
        os.makedirs(folder(variant), exist_ok=True)
    jobs = []
    for dex_id, entry in sorted(pokedex.items(), key=lambda kv: int(kv[0])):
        name = home_name(dex_id, entry["name"])
        if int(dex_id) in SKIP or name is None:
            continue
        for variant in VARIANTS:
            if not os.path.exists(os.path.join(folder(variant), f"{dex_id}.png")):
                jobs.append((variant, dex_id, name))

    added, missing = {}, []
    with ThreadPoolExecutor(WORKERS) as pool:
        for i, (variant, dex_id, url) in enumerate(pool.map(download, jobs), 1):
            if url is None:
                missing.append(f"{variant}/{dex_id} {pokedex[dex_id]['name']}")
            else:
                added[f"pokemon/home/{variant}/{dex_id}"] = url
            if i % 200 == 0:
                print(f"{i}/{len(jobs)}", flush=True)

    manifest.main()
    if added:
        path = os.path.join(ROOT, "manifest.json")
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
        for key, url in added.items():
            m["images"][key]["source"] = url
        with open(path, "w", encoding="utf-8") as f:
            json.dump(m, f, indent=1, ensure_ascii=False)
            f.write("\n")
    print(f"{len(added)} HOME models added, {len(missing)} without one")
    for line in missing:
        print("  none:", line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
