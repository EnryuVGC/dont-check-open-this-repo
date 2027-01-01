# Eclipse image repository

Every image the Eclipse bot sends or draws lives here, and nowhere else.
The bot serves them through a CDN from a **tagged release**:

```
https://cdn.jsdelivr.net/gh/EnryuVGC/dont-check-open-this-repo@<tag>/<path>
```

A tag never changes once it's published, so the CDN can cache every file permanently.
To change an image, publish a new tag and point the bot at it.

## Layout

| Folder | Contents | Key format |
|---|---|---|
| `pokemon/normal/` | Default artwork | `pokemon/normal/<id>` |
| `pokemon/shiny/` | Shiny artwork | `pokemon/shiny/<id>` |
| `pokemon/<variant>/` | Variant artwork: `pink`, `crystal`, `lunar`, `tidal`, `galactic`, `eclipse`, `almian`, `vampiric`, `monsoon-water`, `monsoon-ghost`, `monsoon-electric`, `prism`, `halloween`, `custom`. Mega, Mega-Z and G-Max art uses that form's own Pokédex id | `pokemon/<variant>/<id>` |
| `pokemon/home/<normal\|shiny>/` | Pokémon HOME 3D renders for the trainer card's team tiles, shrunk from PokéAPI's 512×512 to 256×256. Fetched by `tools/home_models.py` | `pokemon/home/<normal\|shiny>/<id>` |
| `skins/` | Old skin art no longer used by the game, kept because old database records may still link to it | `skins/<id>` |
| `guess/` | Guess-the-Pokémon images | `guess/<dex>` |
| `items/mega-stones/` | Mega stone cards | `items/mega-stones/<stone>` |
| `items/z-crystals/` | Z-Crystal cards, by item name (`fairium-z`, `pikanium-z`): the 18 type crystals, the 17 signature ones, and Stellarium Z (`stellarium-z`, `stellarium-z-2`) | `items/z-crystals/<crystal>` |
| `items/orbs/` | Orb cards, by Pokédex id | `items/orbs/<id>` |
| `gyms/<region>/` | Gym leader cards | `gyms/<region>/<leader>` |
| `league/<region>/` | League member cards | `league/<region>/<member>` |
| `badges/<region>/` | Badge images, plus `case` for the empty badge case | `badges/<region>/<badge>` |
| `cards/templates/` | Trainer card templates | `cards/templates/<key>` |
| `battle/backgrounds/` | Battle scene backgrounds: Pokémon Showdown's pixel-art battlefields, named by place (`forest`, `ice-cave`) | `battle/backgrounds/<place>` |
| `battle/sprites/<view>-female/` | Female battle sprites, for the species that look different when female (`<view>` is `front`, `back`, `front-shiny`, `back-shiny`). Fetched by `tools/battle_extras.py` | `battle/sprites/<view>-female/<id>` |
| `battle/sprites/forms/<view>/` | Battle sprites of cosmetic forms the Pokédex doesn't list (Gastrodon East, Vivillon patterns), by Showdown ID | `battle/sprites/forms/<view>/<showdown-id>` |
| `battle/sprites/substitute/` | The substitute doll, `front` and `back` | `battle/sprites/substitute/<view>` |
| `battle/hazards/` | Entry hazards drawn on the field: `stealth-rock-1` to `-3`, `spikes`, `toxic-spikes`, `sticky-web` | `battle/hazards/<name>` |
| `battle/tera-crowns/` | Tera Jewel crowns for the Terastallization card, by type (`fire`, `dragon`), on a white background the bot cuts away. So far: Normal, Fire, Ice, Fighting, Poison, Rock, Bug, Dragon, Dark, Grass | `battle/tera-crowns/<type>` |
| `battle/effects/` | Weather, terrain and room overlays drawn over a battlefield, from Pokémon Showdown: `rain`, `sun`, `sandstorm`, `hail`, `electric-terrain`, `grassy-terrain`, `misty-terrain`, `psychic-terrain`, `trick-room`, `wonder-room`, `magic-room`, `gravity` | `battle/effects/<effect>` |
| `battle/platforms/` | Battle pads the Pokémon stand on, from Pokémon Platinum (daytime): `far` (the opponent's, a whole oval) and `near` (the player's, cut off at the bottom) per terrain | `battle/platforms/<terrain>/<far\|near>` |
| `battle/sprites/` | Battle sprites, Pokémon Showdown's gen5 style: `front`, `back`, `front-shiny`, `back-shiny`. A form Showdown has no sprite for uses its base species' sprite. Fetched by `tools/battle_sprites.py` | `battle/sprites/<view>/<id>` |
| `battle/animated/<view>/` | Animated battle sprites (GIF) for the battle clips, Pokémon Showdown's gen5 style, mostly generations 1-5; the clips draw `battle/sprites/` for the rest. Fetched by `tools/battle_animated.py` | `battle/animated/<view>/<id>` |
| `battle/fx/` | The pictures move animations are made of, from Pokémon Showdown (CC0), with our own lightning, icicle and bone. Fetched by `tools/battle_animated.py`. The animations are in the bot, converted by `tools/move_anims.mjs` | `battle/fx/<name>` |
| `raids/` | World raid bosses | `raids/<boss>` |
| `events/` | Event-specific art | `events/<event>/<name>` |
| `ui/` | Menus, banners and screens (`ui/gyms/`, `ui/league/`, `ui/banners/`, `ui/tutor-drop/`, ...) | `ui/...` |
| `trainers/` | Trainer profile pictures for the trainer card, by character (`ethan`, `hilbert`, `hilda`, `kris`, `nate`, `rosa`, `steven`), on a plain off-white background | `trainers/<name>` |
| `icons/pokemon/` | Small 64×64 menu icons for every Pokédex entry, including forms, megas and G-Max (first frame of the pokeemerald-expansion icon, doubled) | `icons/pokemon/<id>` |

`<id>` is the bot's Pokédex or form id (`25`, `10034`), never zero-padded.

## Rules

- Paths are lowercase letters, digits and hyphens only: no spaces, no underscores, no leading zeros.
- Files keep their original bytes. Nothing is re-encoded or compressed; the format is whatever the source was (`.png` or `.jpg`), except where a tool says it resizes them (`tools/upscale.py`, `tools/home_models.py`).
- Every file is listed in `manifest.json`, and every manifest entry has a file.
- No file over 20 MB.
- Pokémon artwork (every `pokemon/` folder except `home/`) is 1024×1024. `tools/upscale.py` brings any other size there: it pads non-square art to a square, upscales smaller art with Real-ESRGAN and shrinks larger art.

## manifest.json

The bot looks images up by **key** (the path without its extension) and never guesses an extension.

```json
{
 "version": 1,
 "images": {
  "pokemon/normal/25": {"path": "pokemon/normal/25.jpg", "bytes": 21034, "sha256": "…", "source": "https://t.me/eclipseimage/26"}
 },
 "legacy": {
  "https://t.me/eclipseimage/26": "pokemon/normal/25"
 }
}
```

- `images`: key → file path, size, SHA-256, and where the file originally came from.
- `legacy`: old URL → key. Some old URLs are stored in the bot's database (skins, now the `prism`, `halloween` and `custom` variants), so the bot uses this map to find their new location without a data migration.

## Adding or replacing an image

1. Put the file at its path, following the rules above.
2. Run `python3 tools/manifest.py` to update `manifest.json`.
3. Run `python3 tools/validate.py` (CI runs it on every push too).
4. Commit, push, and tag a new release (`v2`, `v3`, ...).
5. Set the bot's image ref to the new tag.
