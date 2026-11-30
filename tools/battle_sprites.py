"""Download the battle sprites into battle/sprites/, then update manifest.json.

Battle scenes draw Pokémon Showdown's gen5-style sprites: the player's Pokémon
from behind, the opponent's from the front, each in a normal and a shiny
version. Every bot Pokédex entry gets four files, keyed by its Pokédex id:

    battle/sprites/front/<id>.png        battle/sprites/back/<id>.png
    battle/sprites/front-shiny/<id>.png  battle/sprites/back-shiny/<id>.png

The sprite name comes from Showdown's own data (`spriteid`), found through the
`showdown` field of the bot's pokedex.json. When Showdown has no sprite for a
form, its base species' sprite is used. Files that already exist aren't
downloaded again, so re-running only fetches what is missing.

Usage: python3 tools/battle_sprites.py <pokemon-showdown checkout> <bot pokedex.json>
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import manifest
from validate import ROOT

BASE = "https://play.pokemonshowdown.com/sprites"
KINDS = {"front": "gen5", "back": "gen5-back", "front-shiny": "gen5-shiny", "back-shiny": "gen5-back-shiny"}
WORKERS = 6

# Prints {showdown species id: [sprite id, base species sprite id]}.
SPRITE_IDS_JS = """
const {Dex} = require(require('path').join(process.argv[1], 'dist', 'sim', 'dex'));
const out = {};
for (const id of JSON.parse(require('fs').readFileSync(0, 'utf8'))) {
    const s = Dex.species.get(id);
    if (!s.exists) continue;
    out[id] = [s.spriteid, Dex.species.get(s.baseSpecies).spriteid];
}
console.log(JSON.stringify(out));
"""


def sprite_ids(showdown: str, ids: list[str]) -> dict[str, list[str]]:
    res = subprocess.run(["node", "-e", SPRITE_IDS_JS, showdown], input=json.dumps(ids),
                         capture_output=True, text=True, check=True)
    return json.loads(res.stdout)


def fetch(url: str, method: str = "GET") -> bytes | None:
    """The file at url (b"" for HEAD), or None if it doesn't exist. Retries
    transient errors: rate limits, server errors and dropped connections."""
    req = urllib.request.Request(url, method=method, headers={"User-Agent": "image-sync/1.0"})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code not in (429, 500, 502, 503, 504):
                raise
        except OSError:  # URLError, timeouts, connection resets
            pass
        time.sleep(2 ** attempt)
    raise RuntimeError(f"giving up on {url}")


def download(job: tuple[str, str, list[str]]) -> tuple[str, str | None]:
    """Fetches the first of the candidate sprite ids that exists; returns (path, source)."""
    kind, dex_id, candidates = job
    rel = f"battle/sprites/{kind}/{dex_id}.png"
    dest = os.path.join(ROOT, rel)
    if os.path.exists(dest):
        # Already downloaded: find which candidate it came from.
        for sprite in candidates[:-1]:
            url = f"{BASE}/{KINDS[kind]}/{sprite}.png"
            if fetch(url, "HEAD") is not None:
                return rel, url
        return rel, f"{BASE}/{KINDS[kind]}/{candidates[-1]}.png"
    for sprite in candidates:
        url = f"{BASE}/{KINDS[kind]}/{sprite}.png"
        data = fetch(url)
        if data is None:
            continue
        if not data.startswith(b"\x89PNG"):
            raise RuntimeError(f"{url} is not a PNG")
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(data)
        return rel, url
    return rel, None


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__.strip().splitlines()[-1])
        return 2
    showdown, pokedex_path = sys.argv[1:]
    with open(pokedex_path, encoding="utf-8") as f:
        pokedex = json.load(f)
    ids = sprite_ids(showdown, sorted({e["showdown"] for e in pokedex.values()}))

    jobs = []
    for dex_id, entry in sorted(pokedex.items(), key=lambda kv: int(kv[0])):
        sprite, base = ids.get(entry["showdown"], [None, None])
        if sprite is None:
            print(f"{dex_id} {entry['name']}: Showdown has no species {entry['showdown']!r}")
            continue
        candidates = [sprite] if sprite == base else [sprite, base]
        jobs += [(kind, dex_id, candidates) for kind in KINDS]

    sources, missing = {}, []
    with ThreadPoolExecutor(WORKERS) as pool:
        for rel, source in pool.map(download, jobs):
            if source is None:
                missing.append(rel)
            else:
                sources[os.path.splitext(rel)[0]] = source

    manifest.main()
    if sources:
        path = os.path.join(ROOT, "manifest.json")
        with open(path, encoding="utf-8") as f:
            m = json.load(f)
        for key, url in sources.items():
            m["images"][key]["source"] = url
        with open(path, "w", encoding="utf-8") as f:
            json.dump(m, f, indent=1, ensure_ascii=False)
            f.write("\n")
    print(f"{len(sources)} sprites, {len(missing)} not on Showdown")
    for rel in missing:
        print("  missing:", rel)
    return 0


if __name__ == "__main__":
    sys.exit(main())
