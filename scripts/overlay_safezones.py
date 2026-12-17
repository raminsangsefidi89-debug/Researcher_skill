#!/usr/bin/env python3
"""overlay_safezones.py — draw approximate platform safe zones onto a frame -> JPG.

Reads fractions from config/safezones.json (approximate; repo safe-zones article
is the source of truth). Red bands = UI overlay risk area, green box = safe area.
Usage:
  python overlay_safezones.py <image> --platform instagram_reels|instagram_story|
      youtube_shorts|youtube_thumb --out <out.jpg> [--config <safezones.json>]
For instagram_grid_cover: --platform instagram_grid_cover draws the center square crop.
No network / no API.
"""
import argparse
import json
import os
import sys


def _font(size):
    from PIL import ImageFont
    for cand in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    ):
        if os.path.isfile(cand):
            try:
                return ImageFont.truetype(cand, size)
            except Exception:
                pass
    return ImageFont.load_default()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("--platform", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--config", default=os.path.join(os.path.dirname(__file__), "..", "config", "safezones.json"))
    args = ap.parse_args()

    from PIL import Image, ImageDraw

    with open(args.config) as f:
        cfg = json.load(f)
    platforms = cfg["platforms"]
    if args.platform not in platforms:
        print(json.dumps({"ok": False,
                          "errors": ["unknown platform; choose one of: " + ", ".join(platforms)]}))
        return
    spec = platforms[args.platform]
    img = Image.open(args.image).convert("RGB")
    W, H = img.size
    draw = ImageDraw.Draw(img, "RGBA")

    if spec.get("crop") == "center-square":
        side = min(W, H)
        x0, y0 = (W - side) // 2, (H - side) // 2
        box = (x0, y0, x0 + side, y0 + side)
        draw.rectangle((0, 0, W, y0), fill=(239, 68, 68, 90))          # top crop-away
        draw.rectangle((0, y0 + side, W, H), fill=(239, 68, 68, 90))   # bottom crop-away
        if x0 > 0:
            draw.rectangle((0, 0, x0, H), fill=(239, 68, 68, 90))
            draw.rectangle((x0 + side, 0, W, H), fill=(239, 68, 68, 90))
        draw.rectangle(box, outline=(34, 197, 94, 255), width=6)
        label = spec["label"] + " — square crop"
    else:
        top = int(H * spec["top"])
        right = int(W * spec["right"])
        bottom = int(H * spec["bottom"])
        left = int(W * spec["left"])
        # red = unsafe bands (where platform UI may overlap)
        draw.rectangle((0, 0, W, top), fill=(239, 68, 68, 90))
        draw.rectangle((0, H - bottom, W, H), fill=(239, 68, 68, 90))
        draw.rectangle((W - right, top, W, H - bottom), fill=(239, 68, 68, 90))
        if left:
            draw.rectangle((0, top, left, H - bottom), fill=(239, 68, 68, 70))
        # green = safe area
        safe = (left, top, W - right, H - bottom)
        draw.rectangle(safe, outline=(34, 197, 94, 255), width=6)
        label = spec["label"]

    f = _font(max(20, W // 34))
    draw.text((14, 10), label + " (approx — verify in-app)", fill=(255, 255, 255, 255), font=f,
              stroke_width=4, stroke_fill=(0, 0, 0, 200))
    os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
    img.save(args.out, quality=92)
    print(json.dumps({
        "ok": True,
        "out": os.path.abspath(args.out),
        "platform": args.platform,
        "size": [W, H],
        "fractions": {k: spec.get(k) for k in ("top", "right", "bottom", "left") if k in spec},
        "notes": spec.get("notes"),
        "source": cfg.get("source"),
        "approximate": True,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
