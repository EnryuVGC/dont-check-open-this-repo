"""Bring every Pokémon artwork image to 1024x1024.

Covers each folder under pokemon/ except home/ (the trainer card's 256x256
renders). An image that is already 1024x1024 is left alone, so the tool can be
stopped and run again. For the rest:

- Not square: padded to a square, never cropped. The border is transparent when
  the edges it touches are, otherwise their median colour (white for most art,
  black for art drawn on black).
- Smaller than 1024: upscaled 4x with Real-ESRGAN's anime model
  (realesrgan-x4plus-anime, made for flat-shaded art; it keeps transparency),
  then shrunk to 1024 with Lanczos.
- Larger than 1024: shrunk to 1024 with Lanczos.

Each file is written back under the same name and format (PNG stays PNG, JPG
stays JPG at quality 95), so manifest keys don't change.

Needs the realesrgan-ncnn-vulkan binary with its models/ folder beside it:
https://github.com/xinntao/Real-ESRGAN/releases (realesrgan-ncnn-vulkan-*-macos.zip)

Usage: python3 tools/upscale.py <path to realesrgan-ncnn-vulkan>
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile

from PIL import Image

import manifest
from validate import ROOT

SKIP = ("home",)
MODEL = "realesrgan-x4plus-anime"
SIZE = 1024
BATCH = 50  # files per Real-ESRGAN run; progress is saved after each batch


def pending() -> list[str]:
    """Paths (relative to ROOT) of artwork that isn't SIZE x SIZE."""
    out = []
    base = os.path.join(ROOT, "pokemon")
    for variant in sorted(os.listdir(base)):
        folder = os.path.join(base, variant)
        if variant in SKIP or not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            if not name.endswith((".png", ".jpg")):
                continue
            with Image.open(os.path.join(folder, name)) as im:
                if im.size != (SIZE, SIZE):
                    out.append(os.path.join("pokemon", variant, name))
    return out


def squared(im: Image.Image) -> Image.Image:
    """The image as RGBA, padded to a square with its edges' colour."""
    im = im.convert("RGBA")
    w, h = im.size
    if w == h:
        return im
    # The two edges the border will touch: left and right of tall art, top and bottom of wide.
    if h > w:
        edge = [im.getpixel((x, y)) for y in range(h) for x in (0, w - 1)]
    else:
        edge = [im.getpixel((x, y)) for x in range(w) for y in (0, h - 1)]
    mid = len(edge) // 2
    if sorted(c[3] for c in edge)[mid] < 128:
        fill = (0, 0, 0, 0)
    else:
        fill = tuple(sorted(c[i] for c in edge)[mid] for i in range(3)) + (255,)
    side = max(w, h)
    out = Image.new("RGBA", (side, side), fill)
    out.paste(im, ((side - w) // 2, (side - h) // 2))
    return out


def save(art: Image.Image, rel: str, opaque: bool) -> None:
    path = os.path.join(ROOT, rel)
    tmp = path + ".tmp"
    if rel.endswith(".jpg"):
        art.convert("RGB").save(tmp, "JPEG", quality=95)
    else:
        (art.convert("RGB") if opaque else art).save(tmp, "PNG", optimize=True)
    os.replace(tmp, path)  # never leave a half-written image


def process(binary: str, batch: list[str]) -> None:
    small = []
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = os.path.join(tmp, "in"), os.path.join(tmp, "out")
        os.mkdir(src)
        os.mkdir(dst)
        for i, rel in enumerate(batch):
            with Image.open(os.path.join(ROOT, rel)) as im:
                opaque = im.mode != "RGBA"
                art = squared(im)
            if art.width < SIZE:
                art.save(os.path.join(src, f"{i}.png"))
                small.append((i, rel, opaque))
            else:
                save(art.resize((SIZE, SIZE), Image.Resampling.LANCZOS), rel, opaque)
        if not small:
            return
        subprocess.run(
            [binary, "-i", src, "-o", dst, "-n", MODEL, "-s", "4", "-f", "png"],
            cwd=os.path.dirname(os.path.abspath(binary)),
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        missing = [rel for i, rel, _ in small if not os.path.exists(os.path.join(dst, f"{i}.png"))]
        if missing:
            raise RuntimeError(f"Real-ESRGAN wrote nothing for {missing[:5]}")
        for i, rel, opaque in small:
            with Image.open(os.path.join(dst, f"{i}.png")) as big:
                art = big.convert("RGBA").resize((SIZE, SIZE), Image.Resampling.LANCZOS)
            save(art, rel, opaque)


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__.strip().splitlines()[-1])
        return 2
    binary = sys.argv[1]
    todo = pending()
    print(f"{len(todo)} images to resize", flush=True)
    for start in range(0, len(todo), BATCH):
        batch = todo[start:start + BATCH]
        process(binary, batch)
        print(f"{start + len(batch)}/{len(todo)}", flush=True)
    manifest.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
