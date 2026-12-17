#!/usr/bin/env python3
"""frame_grid.py — build labeled contact-sheet(s) so many frames can be reviewed TOGETHER.

Takes extracted frames (dir of t*.jpg or explicit paths), tiles them into one or more
grid sheets with index + timestamp labels, so the agent can visually inspect every
frame side by side in a single image read.
Usage:
  python frame_grid.py --frames <dir-or-glob> --out <prefix> [--cols 4] [--rows 4]
                       [--tile 420] [--limit 48]
Output JSON: {"ok":true,"sheets":[{"path":..,"frames":[..]}],"frame_count":N}
No network / no API.
"""
import argparse
import glob
import json
import os
import re
import sys


def _ts_from_name(path):
    """Parse timestamp from names produced by extract_frames.py (t%07.2fs.jpg)."""
    num = re.search(r"t(\d+)\.(\d{2})s", os.path.basename(path))
    if num:
        return int(num.group(1)) + int(num.group(2)) / 100.0
    return None


def _ts_for(index, path, fps):
    """Filename timestamp if present, else index/fps when timing metadata was supplied."""
    ts = _ts_from_name(path)
    if ts is not None:
        return ts
    if fps:
        return index / fps
    return None


def collect(frames_arg):
    if os.path.isdir(frames_arg):
        paths = sorted(glob.glob(os.path.join(frames_arg, "*.jpg")) +
                       glob.glob(os.path.join(frames_arg, "*.png")))
    else:
        paths = sorted(glob.glob(frames_arg))
    return paths


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True, help="directory or glob of images")
    ap.add_argument("--out", required=True, help="output prefix, e.g. /tmp/x/sheet")
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--rows", type=int, default=4)
    ap.add_argument("--tile", type=int, default=420, help="tile height in px")
    ap.add_argument("--thumb-width", type=int, default=None,
                    help="thumbnail width in px (overrides --tile; height derived from aspect)")
    ap.add_argument("--fps", type=float, default=None,
                    help="timing metadata: frame rate, used for labels when filenames lack timestamps")
    ap.add_argument("--duration", type=float, default=None,
                    help="timing metadata: duration in seconds (sanity check on sampling coverage)")
    ap.add_argument("--limit", type=int, default=48, help="max frames total")
    args = ap.parse_args()

    from PIL import Image, ImageDraw, ImageFont

    paths = collect(args.frames)[: args.limit]
    if not paths:
        print(json.dumps({"ok": False, "errors": ["no frames found: " + args.frames]}))
        return

    per_sheet = args.cols * args.rows
    # uniform tile box (preserve aspect inside, pad with dark bg)
    im0 = Image.open(paths[0])
    ar = im0.size[0] / im0.size[1]
    if args.thumb_width:
        tile_w = max(80, int(args.thumb_width))
        tile_h = max(80, int(round(args.thumb_width / ar)))
    else:
        tile_w = max(80, int(round(args.tile * ar)))
        tile_h = args.tile
    label_h = 34
    pad = 8

    def font(sz):
        for cand in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                     "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
            if os.path.isfile(cand):
                try:
                    return ImageFont.truetype(cand, sz)
                except Exception:
                    pass
        return ImageFont.load_default()

    f = font(22)
    sheets = []
    out_dir = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(out_dir or ".", exist_ok=True)

    for si in range(0, len(paths), per_sheet):
        chunk = paths[si:si + per_sheet]
        cols = min(args.cols, len(chunk))
        rows = (len(chunk) + args.cols - 1) // args.cols
        W = args.cols * (tile_w + pad) + pad
        H = rows * (tile_h + label_h + pad) + pad
        sheet = Image.new("RGB", (W, H), (16, 16, 20))
        draw = ImageDraw.Draw(sheet)
        for i, p in enumerate(chunk):
            r, c = divmod(i, args.cols)
            x = pad + c * (tile_w + pad)
            y = pad + r * (tile_h + label_h + pad)
            try:
                im = Image.open(p).convert("RGB")
            except Exception:
                continue
            im.thumbnail((tile_w, tile_h))
            ox = x + (tile_w - im.size[0]) // 2
            sheet.paste(im, (ox, y))
            ts = _ts_for(si + i, p, args.fps)
            label = "#%02d" % (si + i + 1)
            if ts is not None:
                label += "  t=%.2fs" % ts
            draw.text((x + 4, y + tile_h + 4), label, fill=(240, 240, 240), font=f)
        name = args.out if len(paths) <= per_sheet else "%s-%02d.jpg" % (args.out, si // per_sheet + 1)
        if not name.lower().endswith((".jpg", ".png")):
            name += ".jpg"
        sheet.save(name, quality=88)
        sheets.append({"path": os.path.abspath(name), "frames": chunk})

    timing = {
        "fps": args.fps,
        "duration_s": args.duration,
        "label_source": ("filename" if all(_ts_from_name(p) is not None for p in paths)
                         else ("fps-fallback" if args.fps else "none")),
    }
    if args.duration and paths:
        last = _ts_for(len(paths) - 1, paths[-1], args.fps)
        if last is not None:
            timing["last_label_s"] = round(last, 2)
            timing["covers_duration"] = bool(last >= 0.9 * args.duration)

    print(json.dumps({"ok": True, "frame_count": len(paths),
                      "per_sheet": per_sheet, "timing": timing,
                      "sheets": sheets}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
