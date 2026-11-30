"""Download the battle scenes' extra images, then update manifest.json.

From Pokémon Showdown, besides the sprites battle_sprites.py fetches:

    battle/sprites/<view>-female/<id>.png    female sprites, for the species that
                                             look different when female
    battle/sprites/forms/<view>/<form>.png   cosmetic forms the Pokédex doesn't
                                             list (Gastrodon East, Vivillon
                                             patterns), by Showdown ID
    battle/sprites/substitute/<front|back>.png
    battle/hazards/<name>.png                Stealth Rock, Spikes, Toxic Spikes
                                             and Sticky Web on the field

<view> is front, back, front-shiny or back-shiny. Files that already exist are
skipped, so re-running only fetches what is missing.

Usage: python3 tools/battle_extras.py <pokemon-showdown checkout> <bot pokedex.json>
"""
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import manifest
from battle_sprites import BASE, KINDS, WORKERS, fetch
from validate import ROOT

FX = "https://play.pokemonshowdown.com/fx"
HAZARDS = {
    "stealth-rock-1": f"{FX}/rock1.png",
    "stealth-rock-2": f"{FX}/rock2.png",
    "stealth-rock-3": f"{FX}/rock3.png",
    "spikes": f"{FX}/caltrop.png",
    "toxic-spikes": f"{FX}/poisoncaltrop.png",
    "sticky-web": f"{FX}/web.png",
}
SUBSTITUTE = {
    "front": f"{BASE}/substitutes/gen5/substitute.png",
    "back": f"{BASE}/substitutes/gen5-back/substitute.png",
}

# Prints {"species": {showdown id: [sprite id, gender is mixed]},
#         "forms": {showdown id: sprite id}} — forms being cosmetic formes.
SPECIES_JS = """
const {Dex} = require(require('path').join(process.argv[1], 'dist', 'sim', 'dex'));
const out = {species: {}, forms: {}};
for (const id of JSON.parse(require('fs').readFileSync(0, 'utf8'))) {
    const s = Dex.species.get(id);
    if (!s.exists) continue;
    out.species[id] = [s.spriteid, !s.gender];
    for (const name of s.cosmeticFormes || []) {
        const f = Dex.species.get(name);
        if (f.exists) out.forms[f.id] = f.spriteid;
    }
}
console.log(JSON.stringify(out));
"""


def save(rel: str, url: str) -> str | None:
    """Downloads url to rel; returns the url, "" if rel exists, None if url is missing."""
    dest = os.path.join(ROOT, rel)
    if os.path.exists(dest):
        return ""
    data = fetch(url)
    if data is None:
        return None
    if not data.startswith(b"\x89PNG"):
        raise RuntimeError(f"{url} is not a PNG")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "wb") as f:
        f.write(data)
    return url


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__.strip().splitlines()[-1])
        return 2
    showdown, pokedex_path = sys.argv[1:]
    with open(pokedex_path, encoding="utf-8") as f:
        pokedex = json.load(f)
    res = subprocess.run(["node", "-e", SPECIES_JS, showdown], capture_output=True, text=True, check=True,
                         input=json.dumps(sorted({e["showdown"] for e in pokedex.values()})))
    data = json.loads(res.stdout)
    sources = {}

    def record(rel, url):
        if url:
            sources[os.path.splitext(rel)[0]] = url

    # Female sprites: probe the front sprite of every species with both
    # genders, then fetch the other views of those that have one.
    mixed = [(i, data["species"][e["showdown"]][0]) for i, e in pokedex.items()
             if e["showdown"] in data["species"] and data["species"][e["showdown"]][1]]
    with ThreadPoolExecutor(WORKERS) as pool:
        def front(job):
            dex_id, sprite = job
            rel = f"battle/sprites/front-female/{dex_id}.png"
            return job, rel, save(rel, f"{BASE}/gen5/{sprite}-f.png")
        female = []
        for job, rel, url in pool.map(front, mixed):
            if url is not None:
                female.append(job)
                record(rel, url)
        jobs = [(f"battle/sprites/{kind}-female/{dex_id}.png", f"{BASE}/{KINDS[kind]}/{sprite}-f.png")
                for dex_id, sprite in female for kind in KINDS if kind != "front"]
        jobs += [(f"battle/sprites/forms/{kind}/{form}.png", f"{BASE}/{KINDS[kind]}/{sprite}.png")
                 for form, sprite in data["forms"].items() for kind in KINDS]
        jobs += [(f"battle/sprites/substitute/{side}.png", url) for side, url in SUBSTITUTE.items()]
        jobs += [(f"battle/hazards/{name}.png", url) for name, url in HAZARDS.items()]
        missing = []
        for (rel, url), got in zip(jobs, pool.map(lambda j: save(*j), jobs)):
            if got is None:
                missing.append(rel)
            record(rel, got)

    manifest.main()
    path = os.path.join(ROOT, "manifest.json")
    with open(path, encoding="utf-8") as f:
        m = json.load(f)
    for key, url in sources.items():
        m["images"][key]["source"] = url
    with open(path, "w", encoding="utf-8") as f:
        json.dump(m, f, indent=1, ensure_ascii=False)
        f.write("\n")
    print(f"{len(female)} species with female sprites, {len(data['forms'])} cosmetic forms, "
          f"{len(sources)} files downloaded, {len(missing)} missing")
    for rel in missing:
        print("  missing:", rel)
    return 0


if __name__ == "__main__":
    sys.exit(main())
