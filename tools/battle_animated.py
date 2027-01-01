"""Download what the battle clips are drawn from, then update manifest.json.

From Pokémon Showdown:

    battle/animated/<view>/<id>.gif   the animated gen5-style sprites. <view> is
                                      front, back, front-shiny or back-shiny, <id>
                                      the bot's Pokédex id. Showdown has them for
                                      most of generations 1-5; the clips draw the
                                      still sprite for the rest.
    battle/fx/<name>.png              the pictures move animations are made of

Showdown's fx pictures are public domain (CC0), except the lightning, icicle,
bone and Pokémon Online rock ones. Those aren't downloaded: lightning, icicle,
icicle-pink and bone are drawn here, and the clips use rock3 for every rock.

Files that already exist are skipped, so re-running only fetches what is missing.

Usage: python3 tools/battle_animated.py <pokemon-showdown checkout> <bot pokedex.json>
"""
import json
import os
import random
import sys
from concurrent.futures import ThreadPoolExecutor

from PIL import Image, ImageDraw

import manifest
from battle_sprites import BASE, WORKERS, fetch, sprite_ids
from validate import ROOT

KINDS = {"front": "gen5ani", "back": "gen5ani-back", "front-shiny": "gen5ani-shiny", "back-shiny": "gen5ani-back-shiny"}
FX = "https://play.pokemonshowdown.com/fx"
FX_NAMES = """alpha angry blackwisp bluefireball bottombite electroball energyball feather fireball fist fist1
flareball foot gear greenmetal1 greenmetal2 heart hitmarker iceball impact leaf1 leaf2 leftchop leftclaw leftslash
mistball moon mudwisp omega petal pointer poisoncaltrop caltrop poisonwisp pokeball purplewisp rainbow rightchop
rightclaw rightslash rock3 shadowball shell shine sound stare sword topbite ultra waterwisp web wisp z-symbol""".split()


def download(job: tuple[str, str]) -> tuple[str, str | None]:
    rel, url = job
    dest = os.path.join(ROOT, rel)
    if os.path.exists(dest):
        return rel, url
    data = fetch(url)
    if data is None:
        return rel, None
    if not data.startswith((b"GIF8", b"\x89PNG")):
        raise RuntimeError(f"{url} is not an image")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    with open(dest, "wb") as f:
        f.write(data)
    return rel, url


def lightning() -> Image.Image:
    rnd = random.Random(7)
    img = Image.new("RGBA", (82, 229))
    draw = ImageDraw.Draw(img)
    points = [(41, 0)]
    for y in range(22, 229, 22):
        points.append((41 + rnd.choice((-1, 1)) * rnd.randint(8, 24), y))
    points.append((41, 228))
    for width, colour in ((17, (255, 214, 40, 90)), (10, (255, 226, 60, 255)), (4, (255, 255, 235, 255))):
        draw.line(points, fill=colour, width=width, joint="curve")
    return img


def icicle(edge, body, light) -> Image.Image:
    img = Image.new("RGBA", (80, 60))
    draw = ImageDraw.Draw(img)
    draw.polygon([(2, 30), (24, 14), (62, 10), (78, 30), (62, 50), (24, 46)], fill=edge)
    draw.polygon([(8, 30), (26, 18), (60, 14), (73, 30), (60, 46), (26, 42)], fill=body)
    draw.polygon([(8, 30), (26, 18), (60, 14), (54, 26)], fill=light)
    return img


def bone() -> Image.Image:
    img = Image.new("RGBA", (58, 58))
    draw = ImageDraw.Draw(img)
    for grow, colour in ((2, (96, 84, 72, 255)), (0, (244, 236, 214, 255))):
        draw.line((16, 42, 42, 16), fill=colour, width=8 + 2 * grow)
        for x, y in ((11, 38), (20, 47), (38, 11), (47, 20)):
            draw.ellipse((x - 7 - grow, y - 7 - grow, x + 7 + grow, y + 7 + grow), fill=colour)
    return img


DRAWN = {
    "lightning": lightning,
    "icicle": lambda: icicle((70, 130, 190, 255), (150, 214, 246, 255), (226, 246, 255, 255)),
    "icicle-pink": lambda: icicle((190, 70, 140, 255), (246, 150, 206, 255), (255, 226, 244, 255)),
    "bone": bone,
}


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__.strip().splitlines()[-1])
        return 2
    showdown, pokedex_path = sys.argv[1:]
    with open(pokedex_path, encoding="utf-8") as f:
        pokedex = json.load(f)
    ids = sprite_ids(showdown, sorted({e["showdown"] for e in pokedex.values()}))

    jobs = [(f"battle/fx/{name}.png", f"{FX}/{name}.png") for name in FX_NAMES]
    for dex_id, entry in sorted(pokedex.items(), key=lambda kv: int(kv[0])):
        sprite = ids.get(entry["showdown"], [None])[0]
        if sprite:
            jobs += [(f"battle/animated/{kind}/{dex_id}.gif", f"{BASE}/{folder}/{sprite}.gif")
                     for kind, folder in KINDS.items()]

    with ThreadPoolExecutor(WORKERS) as pool:
        sources = {os.path.splitext(rel)[0]: url for rel, url in pool.map(download, jobs) if url}
    for name, draw in DRAWN.items():
        dest = os.path.join(ROOT, f"battle/fx/{name}.png")
        if not os.path.exists(dest):
            draw().save(dest)
        sources[f"battle/fx/{name}"] = "drawn by tools/battle_animated.py"

    manifest.main()
    path = os.path.join(ROOT, "manifest.json")
    with open(path, encoding="utf-8") as f:
        m = json.load(f)
    for key, source in sources.items():
        m["images"][key]["source"] = source
    with open(path, "w", encoding="utf-8") as f:
        json.dump(m, f, indent=1, ensure_ascii=False)
        f.write("\n")
    for kind in KINDS:
        print(kind, sum(k.startswith(f"battle/animated/{kind}/") for k in sources))
    return 0


if __name__ == "__main__":
    sys.exit(main())
