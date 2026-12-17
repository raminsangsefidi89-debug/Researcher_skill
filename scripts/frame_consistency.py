#!/usr/bin/env python3
"""frame_consistency.py — mine the rules that are CONSTANT across all frames -> JSON.

Given a directory of extracted frames (same video, same size), computes:

  * persistent_static_bands_pct — row/col ranges where *identical* high-detail content
    (header text, watermark, footer) is active in >=band-cover of all frames. These are
    the "same in every frame" overlay rules.
  * persistent_active_bands_pct — row ranges busy in >=active-cover of frames (layout
    zones where content always sits), even if the content itself changes.
  * static_pixel_fraction — share of pixels that never change across frames.
  * consensus_palette — colors covering >=8% of pixels in >=band-cover of frames.
  * safe_zone_occupancy — per unsafe band: ink fraction (strong-edge pixel share) per
    frame, mean, and violation_rate (frames over --ink-thr).
  * per_frame — brightness, contrast, edge density, band ink fractions.
  * variable_elements — colors present in --var-min..band-cover of frames: deliberately
    NOT constant (e.g. pedestal green -> gold -> orange progressions).

Output: structured JSON on stdout (pipeable) + a readable summary on stderr.
The agent cross-checks these computed constants against its visual review of the
contact sheets (frame_grid.py) and reports them as cross-frame rules.
Usage:
  python frame_consistency.py --frames <dir> [--platform instagram_reels]
      [--config <safezones.json>] [--band-cover 0.85] [--active-cover 0.9]
      [--ink-thr 0.012] [--var-min 0.15]
No network / no API. numpy + pillow only.
"""
import argparse
import glob
import json
import os
import sys


def _runs(rows, min_frac=0.006, total=None):
    """contiguous True runs -> [(start,end)]; min_frac keeps ~3+ rows at 427p analysis height."""
    total = total or len(rows)
    out = []
    start = None
    for i, v in enumerate(list(rows) + [False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if (i - start) / total >= min_frac:
                out.append((start, i - 1))
            start = None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", required=True)
    ap.add_argument("--platform", default="instagram_reels")
    ap.add_argument("--config", default=os.path.join(os.path.dirname(__file__), "..", "config", "safezones.json"))
    ap.add_argument("--band-cover", type=float, default=0.85, help="frame fraction for static-identical bands")
    ap.add_argument("--active-cover", type=float, default=0.9, help="frame fraction for always-active layout bands")
    ap.add_argument("--ink-thr", type=float, default=0.012, help="band ink fraction violation threshold")
    ap.add_argument("--var-min", type=float, default=0.15,
                    help="min frame fraction for a color to count as a variable (non-constant) element")
    ap.add_argument("--width", type=int, default=240, help="analysis width (aspect preserved)")
    args = ap.parse_args()

    import numpy as np
    from PIL import Image

    paths = sorted(glob.glob(os.path.join(args.frames, "*.jpg")) +
                   glob.glob(os.path.join(args.frames, "*.png")))
    if not paths:
        print(json.dumps({"ok": False, "errors": ["no frames in " + args.frames]}))
        return

    imgs = []
    for p in paths:
        im = Image.open(p).convert("RGB")
        w, h = im.size
        nh = max(2, int(round(h * args.width / w)))
        imgs.append(np.asarray(im.resize((args.width, nh)), dtype=np.int16))
    H, W = imgs[0].shape[:2]
    imgs = [np.asarray(Image.fromarray(a.astype("uint8")).resize((W, H)), dtype=np.int16)
            if a.shape[:2] != (H, W) else a for a in imgs]
    stack = np.stack(imgs)                       # N,H,W,3
    N = stack.shape[0]
    gray = stack.mean(axis=3)                    # N,H,W

    # ---------- per-frame activity ----------
    row_edge = np.abs(np.diff(gray, axis=2)).mean(axis=2)   # N,H  (horizontal detail per row)
    col_edge = np.abs(np.diff(gray, axis=1)).mean(axis=1)   # N,W  (vertical detail per col)
    row_active = row_edge > 4.0
    col_active = col_edge > 4.0
    row_cover = row_active.mean(axis=0)                      # H  frame-fraction
    col_cover = col_active.mean(axis=0)                      # W

    # ---------- static-identical content ----------
    temporal_range = stack.max(axis=0) - stack.min(axis=0)
    static_mask = temporal_range.max(axis=2) <= 20           # H,W
    mean_img = stack.mean(axis=0)
    gx = np.abs(np.diff(mean_img, axis=1)).mean(axis=2)      # H,W-1
    gy = np.abs(np.diff(mean_img, axis=0)).mean(axis=2)      # H-1,W
    detail = np.zeros((H, W))
    detail[:, :-1] = np.maximum(detail[:, :-1], gx)
    detail[:-1, :] = np.maximum(detail[:-1, :], gy)
    static_detail = static_mask & (detail > 24)
    sd_row = static_detail.mean(axis=1)                      # H spatial fraction
    sd_col = static_detail.mean(axis=0)                      # W

    static_bands_rows = [(a, b) for a, b in _runs(row_cover >= args.band_cover, total=H)
                         if sd_row[a:b + 1].max() >= 0.012]
    static_bands_cols = [(a, b) for a, b in _runs(col_cover >= args.band_cover, total=W)
                         if sd_col[a:b + 1].max() >= 0.004]
    active_bands_rows = _runs(row_cover >= args.active_cover, total=H)

    def pct_runs(runs, total, cover_arr):
        return [{"from_pct": round(100 * a / total, 1),
                 "to_pct": round(100 * (b + 1) / total, 1),
                 "frame_coverage": round(float(cover_arr[a:b + 1].max()), 3)}
                for a, b in runs]

    # ---------- consensus palette ----------
    votes = {}
    for a in imgs:
        q = Image.fromarray(a.astype("uint8")).quantize(colors=6)
        pal = q.getpalette()[:18]
        counts = q.getcolors() or []
        npix = a.shape[0] * a.shape[1]
        seen = set()
        for cnt, idx in counts:
            if cnt < 0.08 * npix:          # color must cover >=8% of the frame
                continue
            r, g, b = pal[idx * 3:idx * 3 + 3]
            key = (r // 24, g // 24, b // 24)
            seen.add(key)
        for k in seen:
            votes[k] = votes.get(k, 0) + 1
    def _hex(k):
        return "#%02x%02x%02x" % (k[0] * 24 + 12, k[1] * 24 + 12, k[2] * 24 + 12)

    ordered = sorted(votes.items(), key=lambda kv: -kv[1])
    consensus = [(_hex(k), round(v / N, 2)) for k, v in ordered if v / N >= args.band_cover]

    # variable elements: per-frame VIVID color (mean of the most-saturated quartile of
    # vivid pixels) bucketed coarsely + hue families. Captures e.g. a pedestal that goes
    # green -> gold -> orange: deliberately NOT constant across frames.
    vivid_votes = {}
    fam_votes = {"green": 0, "warm": 0, "blue": 0, "other": 0}
    for a in stack:
        af = a.astype("float32")
        mx = af.max(axis=2)
        mn = af.min(axis=2)
        sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1), 0)
        mask = (sat >= 0.35) & (mx >= 60)
        if int(mask.sum()) < 0.005 * H * W:
            continue
        ss = sat[mask]
        keep = np.argsort(ss)[-max(1, ss.size // 4):]
        c = af[mask][keep].mean(axis=0)
        key = tuple(int(x) // 32 for x in c)
        vivid_votes[key] = vivid_votes.get(key, 0) + 1
        r, g, b = c
        if g > r + 15 and g > b + 15:
            fam_votes["green"] += 1
        elif r > g + 15 and r > b + 15:
            fam_votes["warm"] += 1
        elif b > r + 15 and b > g + 15:
            fam_votes["blue"] += 1
        else:
            fam_votes["other"] += 1

    def _hex32(k):
        return "#%02x%02x%02x" % (k[0] * 32 + 16, k[1] * 32 + 16, k[2] * 32 + 16)

    variable_colors = [(_hex32(k), round(v / N, 2)) for k, v in
                       sorted(vivid_votes.items(), key=lambda kv: -kv[1])
                       if args.var_min <= v / N < args.band_cover]
    hue_families = {k: round(v / N, 2) for k, v in fam_votes.items() if v / N >= 0.05}

    # ---------- safe-zone ink occupancy ----------
    with open(args.config) as f:
        cfg = json.load(f)
    spec = cfg["platforms"].get(args.platform, {})
    # per-frame strong-edge map (padded to H,W)
    egx = np.zeros((N, H, W)); egx[:, :, :-1] = np.abs(np.diff(gray, axis=2))
    egy = np.zeros((N, H, W)); egy[:, :-1, :] = np.abs(np.diff(gray, axis=1))
    ink = np.maximum(egx, egy) > 30

    bands = {}
    for side in ("top", "right", "bottom", "left"):
        frac = spec.get(side, 0)
        if not frac:
            continue
        if side == "top":
            sl = (slice(0, int(H * frac)), slice(None))
        elif side == "bottom":
            sl = (slice(int(H * (1 - frac)), H), slice(None))
        elif side == "right":
            sl = (slice(None), slice(int(W * (1 - frac)), W))
        else:
            sl = (slice(None), slice(0, int(W * frac)))
        region = ink[:, sl[0], sl[1]]
        ink_frac = region.reshape(N, -1).mean(axis=1)
        over = ink_frac > args.ink_thr
        bands[side] = {
            "mean_ink_fraction": round(float(ink_frac.mean()), 4),
            "frames_over_threshold": int(over.sum()),
            "violation_rate": round(float(over.mean()), 2),
            "threshold": args.ink_thr,
        }

    # ---------- per-frame stats ----------
    per_frame = []
    for i, p in enumerate(paths):
        per_frame.append({
            "file": os.path.basename(p),
            "brightness": round(float(gray[i].mean()), 1),
            "contrast": round(float(gray[i].std()), 1),
            "edge_density": round(float(row_edge[i].mean()), 2),
            "top_ink": round(float(ink[i, 0:int(H * spec.get("top", 0)), :].mean()), 4)
                       if spec.get("top") else 0.0,
            "bottom_ink": round(float(ink[i, int(H * (1 - spec.get("bottom", 0))):, :].mean()), 4)
                          if spec.get("bottom") else 0.0,
        })

    out = {
        "ok": True,
        "tool": "numpy+pillow",
        "frame_count": N,
        "analysis_size": [W, H],
        "constants": {
            "persistent_static_bands_pct": {
                "rows_top_to_bottom": pct_runs(static_bands_rows, H, sd_row * 0 + row_cover),
                "cols_left_to_right": pct_runs(static_bands_cols, W, sd_col * 0 + col_cover),
            },
            "persistent_active_bands_pct": pct_runs(active_bands_rows, H, row_cover),
            "static_pixel_fraction": round(float(static_mask.mean()), 3),
            "consensus_palette": consensus,
            "safe_zone_occupancy": bands,
        },
        "per_frame": per_frame,
        "variable_elements": {
            "vivid_colors": variable_colors,
            "hue_families": hue_families,
            "note": ("Vivid colors present in %.0f%%-%.0f%% of frames + hue-family "
                     "coverage: deliberately NOT constant (e.g. pedestal green -> gold "
                     "-> orange). Cross-check the progression on the contact sheet."
                     % (args.var_min * 100, args.band_cover * 100)),
        },
        "notes": [
            "persistent_static = identical detail active in >=%.0f%% of frames (watermark/header/footer rules)." % (args.band_cover * 100),
            "persistent_active = rows busy in >=%.0f%% of frames (layout zones; content may differ)." % (args.active_cover * 100),
            "Safe-zone ink = share of strong-edge pixels in approximate unsafe bands; threshold %.3f. Confirm by eye on contact sheets." % args.ink_thr,
        ],
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))

    # readable summary on stderr so stdout stays pure JSON
    def _bands(runs):
        return ", ".join("%.1f-%.1f%%" % (b["from_pct"], b["to_pct"]) for b in runs) or "none"
    rows_s = out["constants"]["persistent_static_bands_pct"]["rows_top_to_bottom"]
    active_s = out["constants"]["persistent_active_bands_pct"]
    safe = out["constants"]["safe_zone_occupancy"]
    lines = [
        "=== frame_consistency: %d frames, %dx%d ===" % (N, W, H),
        "static bands (rows): %s   [frame coverage]" % _bands(rows_s),
        "  -> " + "; ".join("from %.1f%% to %.1f%% cov %.3f" % (b["from_pct"], b["to_pct"], b["frame_coverage"]) for b in rows_s),
        "active layout bands (rows): " + "; ".join(
            "from %.1f%% to %.1f%% cov %.3f" % (b["from_pct"], b["to_pct"], b["frame_coverage"]) for b in active_s),
        "static pixel fraction: %.3f" % out["constants"]["static_pixel_fraction"],
        "constant palette (>= %.0f%% frames): %s" % (
            args.band_cover * 100,
            ", ".join("%s (%.0f%%)" % (c[0], c[1] * 100) for c in consensus) or "none"),
        "variable elements — vivid colors (%.0f-%.0f%% frames): %s" % (
            args.var_min * 100, args.band_cover * 100,
            ", ".join("%s (%.0f%%)" % (c[0], c[1] * 100) for c in variable_colors[:8]) or "none"),
        "variable elements — hue families: " + ", ".join(
            "%s %.0f%%" % (k, v * 100) for k, v in hue_families.items()),
        "safe-zone violation rates: " + " · ".join(
            "%s %.2f" % (k, v["violation_rate"]) for k, v in safe.items()),
        "per-frame stats: %d entries (brightness/contrast/edge/band ink)" % len(per_frame),
    ]
    print("\n".join(lines), file=sys.stderr)


if __name__ == "__main__":
    main()
