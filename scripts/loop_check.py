#!/usr/bin/env python3
"""loop_check.py — is the video loopable (first frame ≈ last frame)? -> JSON.

Reels/Shorts loop automatically; a visible jump at the seam hurts watch time.
Computes mean absolute difference and per-channel histogram intersection between
the first decoded frame and the last decoded frame. Heuristic verdict only.
Usage: python loop_check.py <video>
"""
import json
import sys


def last_frame(path):
    import av
    container = av.open(path)
    vstream = container.streams.video[0]
    dur = (container.duration / 1e6) if container.duration else 0
    # seek near the end, decode forward to EOF
    if dur:
        container.seek(int(max(0.0, dur - 0.5) * 1_000_000), stream=vstream,
                       any_frame=False, backward=True)
    last = None
    for frame in container.decode(video=0):
        last = frame
    container.close()
    return last


def first_frame(path):
    import av
    container = av.open(path)
    frame = next(container.decode(video=0), None)
    container.close()
    return frame


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"ok": False, "errors": ["usage: loop_check.py <video>"]}))
        return
    path = sys.argv[1]
    try:
        import av  # noqa: F401
        import numpy as np
    except ImportError as exc:
        print(json.dumps({"ok": False, "errors": ["missing dependency: " + str(exc)]}))
        return
    try:
        f0 = first_frame(path)
        f1 = last_frame(path)
        if f0 is None or f1 is None:
            print(json.dumps({"ok": False, "errors": ["could not decode first/last frame"]}))
            return
        a = f0.to_ndarray(format="rgb24")[::4, ::4].astype("int16")
        b = f1.to_ndarray(format="rgb24")[::4, ::4].astype("int16")
        mae = float(np.abs(a - b).mean())
        hist_ok = []
        for c in range(3):
            h0, _ = np.histogram(a[:, :, c], bins=32, range=(0, 255))
            h1, _ = np.histogram(b[:, :, c], bins=32, range=(0, 255))
            h0 = h0 / max(h0.sum(), 1)
            h1 = h1 / max(h1.sum(), 1)
            hist_ok.append(float(np.minimum(h0, h1).sum()))
        hist = round(sum(hist_ok) / len(hist_ok), 4)
        verdict = "seamless" if mae < 8 and hist > 0.85 else (
            "likely-ok" if mae < 18 and hist > 0.7 else "visible-jump")
        print(json.dumps({
            "ok": True,
            "tool": "pyav+numpy",
            "mean_abs_diff": round(mae, 2),
            "histogram_intersection": hist,
            "verdict": verdict,
            "note": "heuristic on downsampled RGB; confirm by eye on the two frames",
            "t_first": f0.time,
            "t_last": f1.time,
        }, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({"ok": False, "errors": [str(exc)]}))


if __name__ == "__main__":
    main()
