#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build the Kung Fu Whale .ico from a rendered logo screenshot.

The setup script normally renders whale-logo.svg in a headless browser on a teal tile and passes
that PNG here. When browser rendering is unavailable, --fallback draws a simple branded tile so a
build can still complete offline.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

SIZES = [(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (96, 96), (128, 128), (256, 256)]
ACCENT = (11, 122, 117, 255)


def rounded_square(size, radius_ratio=0.2):
    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    radius = int(size * radius_ratio)
    draw.rounded_rectangle([0, 0, size - 1, size - 1], radius=radius, fill=ACCENT)
    return image


def fallback_icon(size=512):
    image = rounded_square(size)
    draw = ImageDraw.Draw(image)
    font = None
    for name in ("msyhbd.ttc", "msyh.ttc", "segoeuib.ttf", "arialbd.ttf"):
        try:
            font = ImageFont.truetype(name, int(size * 0.52))
            break
        except OSError:
            continue
    if font is None:
        font = ImageFont.load_default()
    text = "鲸"
    try:
        box = draw.textbbox((0, 0), text, font=font)
        width, height = box[2] - box[0], box[3] - box[1]
        draw.text(((size - width) / 2 - box[0], (size - height) / 2 - box[1]), text, font=font, fill=(255, 255, 255, 255))
    except Exception:
        draw.text((size * 0.25, size * 0.2), "KFW", font=font, fill=(255, 255, 255, 255))
    return image


def prepare(source):
    image = Image.open(source).convert("RGBA")
    # The screenshot is a square teal tile. Round its corners for a modern Windows app icon.
    mask = Image.new("L", image.size, 0)
    draw = ImageDraw.Draw(mask)
    radius = int(image.size[0] * 0.2)
    draw.rounded_rectangle([0, 0, image.size[0] - 1, image.size[1] - 1], radius=radius, fill=255)
    image.putalpha(mask)
    return image


def main(argv):
    if len(argv) < 3:
        print("usage: make_icon.py <source.png|--fallback> <out.ico> [out-256.png]", file=sys.stderr)
        return 2
    source = argv[1]
    ico_path = Path(argv[2])
    png_path = Path(argv[3]) if len(argv) > 3 else None

    if source == "--fallback":
        image = fallback_icon(512)
    else:
        image = prepare(source)

    ico_path.parent.mkdir(parents=True, exist_ok=True)
    image.save(ico_path, format="ICO", sizes=SIZES)
    if png_path:
        image.resize((256, 256), Image.LANCZOS).save(png_path, format="PNG")
    print("icon: %s (%d bytes)" % (ico_path, ico_path.stat().st_size))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
