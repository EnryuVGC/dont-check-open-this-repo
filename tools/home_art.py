"""Fill gaps in pokemon/normal/ and pokemon/shiny/ with Pokémon HOME renders.

The official artwork (pokemon/normal, pokemon/shiny) is missing for some
forms: Unown's letters, shiny Silvally types, shiny cosmetic forms. PokéAPI
has HOME renders for most of them. For every bot Pokédex entry without an
image here, this downloads PokéAPI's HOME render as <id>.png:

  - an official id (below 20000) is PokéAPI's own: home[/shiny]/<id>.png;
  - the bot's own form ids (20000+) are named in PokéAPI by species number
    and form: unown-b → home/201-b.png, silvally-fire → home/773-fire.png.

Existing images are never replaced. Forms players can't get (SKIP) are left
out. A form with no render (a Pikachu that can't be shiny) is reported.

Usage: python3 tools/home_art.py <bot pokedex.json>
"""
from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import manifest
from battle_sprites import fetch
from validate import ROOT

BASE = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/other/home"
WORKERS = 6

# Koraidon's and Miraidon's travel modes: never in players' hands.
SKIP = set(range(10264, 10272))

# The bot's own form ids, by name prefix → PokéAPI species number.
SPECIES = {"unown-": 201, "silvally-": 773, "arceus-": 493}


def home_name(dex_id: str, name: str) -> str | None:
    if int(dex_id) < 20000:
        return dex_id
    for prefix, number in SPECIES.items():
        if name.startswith(prefix):
            return f"{number}-{name[len(prefix):]}"
    return None


def existing(variant: str) -> set[str]:
    folder = os.path.join(ROOT, "pokemon", variant)
    return {f.rsplit(".", 1)[0] for f in os.listdir(folder)}


def download(job: tuple[str, str, str]) -> tuple[str, str, str | None]:
    """(variant, id, source URL or None if there's no render)."""
    variant, dex_id, name = job
    url = f"{BASE}/{'shiny/' if variant == 'shiny' else ''}{name}.png"
    data = fetch(url)
    if data is None:
        return variant, dex_id, None
    if not data.startswith(b"\x89PNG"):
        raise RuntimeError(f"{url} is not a PNG")
    with open(os.path.join(ROOT, "pokemon", variant, f"{dex_id}.png"), "wb") as f:
        f.write(data)
    return variant, dex_id, url


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__.strip().splitlines()[-1])
        return 2
    with open(sys.argv[1], encoding="utf-8") as f:
        pokedex = json.load(f)
    have = {v: existing(v) for v in ("normal", "shiny")}
    jobs = []
    for dex_id, entry in sorted(pokedex.items(), key=lambda kv: int(kv[0])):
        name = home_name(dex_id, entry["name"])
        if int(dex_id) in SKIP or name is None:
            continue
        for variant in ("normal", "shiny"):
            if dex_id not in have[variant]:
                jobs.append((variant, dex_id, name))

    added, missing = {}, []
    with ThreadPoolExecutor(WORKERS) as pool:
        for variant, dex_id, url in pool.map(download, jobs):
            if url is None:
                missing.append(f"{variant}/{dex_id} {pokedex[dex_id]['name']}")
            else:
                added[f"pokemon/{variant}/{dex_id}"] = url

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
    print(f"{len(added)} HOME renders added, {len(missing)} without one")
    for m in missing:
        print("  none:", m)
    return 0


if __name__ == "__main__":
    sys.exit(main())
