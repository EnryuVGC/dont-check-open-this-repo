"""Upscale the official art in pokemon/normal/ and pokemon/shiny/ to 1024x1024.

PokéAPI's official artwork is 475x475 (HOME renders 512x512), which looks soft
once the bot enlarges it on cards or Telegram shows it full screen. Each such
PNG is upscaled 4x with Real-ESRGAN's anime model (realesrgan-x4plus-anime,
made for flat-shaded art; it keeps transparency), shrunk to 1024x1024 with
Lanczos and written back under the same file name, so manifest keys don't
change. Files already at 1024 or larger, and JPGs (custom art), are skipped,
so the tool can be stopped and run again.

Needs the realesrgan-ncnn-vulkan binary with its models/ folder beside it:
https://github.com/xinntao/Real-ESRGAN/releases (realesrgan-ncnn-vulkan-*-macos.zip)

Usage: python3 tools/upscale.py <path to realesrgan-ncnn-vulkan>
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

import manifest
from validate import ROOT

VARIANTS = ("normal", "shiny")
MODEL = "realesrgan-x4plus-anime"
SIZE = 1024
BATCH = 50  # files per Real-ESRGAN run; progress is saved after each batch


def pending() -> list[str]:
    """Paths (relative to ROOT) of PNGs smaller than SIZE."""
    out = []
    for variant in VARIANTS:
        folder = os.path.join("pokemon", variant)
        for name in sorted(os.listdir(os.path.join(ROOT, folder))):
            if not name.endswith(".png"):
                continue
            rel = os.path.join(folder, name)
            with Image.open(os.path.join(ROOT, rel)) as im:
                if max(im.size) < SIZE:
                    out.append(rel)
    return out


def upscale_batch(binary: str, batch: list[str]) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = os.path.join(tmp, "in"), os.path.join(tmp, "out")
        os.mkdir(src)
        os.mkdir(dst)
        for i, rel in enumerate(batch):
            shutil.copyfile(os.path.join(ROOT, rel), os.path.join(src, f"{i}.png"))
        subprocess.run(
            [binary, "-i", src, "-o", dst, "-n", MODEL, "-s", "4", "-f", "png"],
            cwd=os.path.dirname(os.path.abspath(binary)),
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        missing = [rel for i, rel in enumerate(batch) if not os.path.exists(os.path.join(dst, f"{i}.png"))]
        if missing:
            raise RuntimeError(f"Real-ESRGAN wrote nothing for {missing[:5]}")
        for i, rel in enumerate(batch):
            with Image.open(os.path.join(dst, f"{i}.png")) as big:
                art = big.convert("RGBA").resize((SIZE, SIZE), Image.Resampling.LANCZOS)
            path = os.path.join(ROOT, rel)
            art.save(path + ".tmp", "PNG", optimize=True)
            os.replace(path + ".tmp", path)  # never leave a half-written image


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__.strip().splitlines()[-1])
        return 2
    binary = sys.argv[1]
    todo = pending()
    print(f"{len(todo)} images to upscale", flush=True)
    for start in range(0, len(todo), BATCH):
        batch = todo[start:start + BATCH]
        upscale_batch(binary, batch)
        print(f"{start + len(batch)}/{len(todo)}", flush=True)
    manifest.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
