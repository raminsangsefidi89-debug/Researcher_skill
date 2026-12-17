#!/usr/bin/env python3
"""extract_frames.py — extract JPG frames from a local video -> JSON list on stdout.

Uses PyAV. No network / no API.
Usage:
  python extract_frames.py <video> --out <dir> [--times 0,0.5,2,15.2] [--every 5]
                            [--cuts <cuts.json>] [--quality 90]
Output JSON: {"ok": true, "frames": [{"path":..., "t":...}, ...]}
--times  explicit timestamps (seconds)
--every  also sample every N seconds across the duration
--cuts   scene_detect.py output; frame extracted at each cut time
"""
import argparse
import json
import os
import sys


def extract(path, out_dir, times, quality=90):
    import av
    os.makedirs(out_dir, exist_ok=True)
    times = sorted({round(max(0.0, float(t)), 3) for t in times})
    results = []
    if not times:
        return results
    container = av.open(path)
    vstream = container.streams.video[0]
    dur = (container.duration / 1e6) if container.duration else None
    targets = [t for t in times if dur is None or t <= dur + 0.05]
    vi = 0
    for target in targets:
        # container-level seek takes AV_TIME_BASE units (microseconds); seeking with
        # stream= would wrongly interpret these values in the stream time_base.
        offset = int(max(0.0, target - 1.0) * 1_000_000)
        container.seek(offset, any_frame=False, backward=True)
        got = None
        for frame in container.decode(video=0):
            t = frame.time if frame.time is not None else 0.0
            if t + 1e-3 >= target:
                got = (t, frame)
                break
        if got is None:
            # try from the very beginning
            container.seek(0)
            for frame in container.decode(video=0):
                t = frame.time if frame.time is not None else 0.0
                if t + 1e-3 >= target:
                    got = (t, frame)
                    break
        if got is None:
            results.append({"path": None, "t": target, "error": "frame not found"})
            continue
        t, frame = got
        name = "t%07.2fs.jpg" % t
        fpath = os.path.join(out_dir, name)
        frame.to_image().save(fpath, quality=quality)
        results.append({"path": os.path.abspath(fpath), "t": round(t, 3)})
        vi += 1
    container.close()
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--times", default="", help="comma-separated seconds")
    ap.add_argument("--every", type=float, default=0, help="sample every N seconds")
    ap.add_argument("--cuts", default="", help="scene_detect.py JSON file")
    ap.add_argument("--quality", type=int, default=90)
    args = ap.parse_args()

    if not os.path.isfile(args.video):
        print(json.dumps({"ok": False, "errors": ["file not found: " + args.video]}))
        return

    times = [float(x) for x in args.times.split(",") if x.strip()]

    # auto hooks when nothing specified: first second + mid + near end handled by caller;
    # default hook set:
    if not times and not args.every and not args.cuts:
        times = [0.0, 0.5, 1.0, 2.0]

    if args.every > 0:
        try:
            import av
            c = av.open(args.video)
            dur = (c.duration / 1e6) if c.duration else 0
            c.close()
            t = 0.0
            while t < dur:
                times.append(t)
                t += args.every
        except Exception as exc:
            print(json.dumps({"ok": False, "errors": ["duration scan failed: " + str(exc)]}))
            return

    if args.cuts:
        try:
            with open(args.cuts) as f:
                cuts = json.load(f)
            for c in cuts.get("cuts", []):
                times.append(float(c["t"]))
        except Exception as exc:
            print(json.dumps({"ok": False, "errors": ["cuts read failed: " + str(exc)]}))
            return

    try:
        frames = extract(args.video, args.out, times, quality=args.quality)
    except Exception as exc:
        print(json.dumps({"ok": False, "errors": [str(exc)]}))
        return
    print(json.dumps({"ok": True, "out_dir": os.path.abspath(args.out), "frames": frames},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
