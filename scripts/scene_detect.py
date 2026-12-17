#!/usr/bin/env python3
"""scene_detect.py — cut/scene detection by frame difference (PyAV + numpy) -> JSON.

No network / no API. Heuristic: decodes at analysis rate, downsamples frames,
mean-absolute-difference vs previous analyzed frame; a spike above --threshold
marks a candidate cut. Fades produce several mid-size steps (flagged as fade-like).
Usage:
  python scene_detect.py <video> [--threshold 26] [--rate 8] [--min-gap 0.35]
Output JSON:
  {"ok":true,"duration_s":..,"cuts":[{"t":..,"score":..,"kind":"cut|fade"}],
   "cuts_per_10s":..,"avg_shot_s":..,"fast_paced":bool}
"""
import argparse
import json
import sys


def analyze(path, threshold=26.0, rate=8.0, min_gap=0.35):
    import av
    import numpy as np

    container = av.open(path)
    vstream = container.streams.video[0]
    duration = (container.duration / 1e6) if container.duration else None

    cuts = []
    prev = None
    last_cut_t = -999.0
    step = max(1, int(round((vstream.average_rate or 30) / rate))) if vstream.average_rate else 4
    idx = 0
    pending = []  # consecutive mid-scores for fade detection

    for frame in container.decode(video=0):
        if idx % step == 0:
            arr = frame.to_ndarray(format="rgb24")[::6, ::6].astype("int16")
            t = frame.time if frame.time is not None else 0.0
            if prev is not None:
                score = float(np.abs(arr - prev).mean())
                if score >= threshold:
                    if t - last_cut_t >= min_gap:
                        cuts.append({"t": round(t, 3), "score": round(score, 1), "kind": "cut"})
                        last_cut_t = t
                        pending = []
                    prev = arr
                    continue
                elif score >= threshold * 0.45:
                    pending.append((t, score))
                    # fade: several consecutive mid-scores spanning >= 0.25s
                    if len(pending) >= 3 and (pending[-1][0] - pending[0][0]) >= 0.25:
                        mid_t = pending[len(pending) // 2][0]
                        if mid_t - last_cut_t >= min_gap:
                            cuts.append({"t": round(mid_t, 3),
                                         "score": round(max(s for _, s in pending), 1),
                                         "kind": "fade"})
                            last_cut_t = mid_t
                        pending = []
                else:
                    pending = []
                prev = arr
            else:
                prev = arr
        idx += 1
    container.close()

    duration = duration or (cuts[-1]["t"] + 1.0 if cuts else 0.0)
    n = len(cuts)
    per_10 = round(n * 10.0 / duration, 2) if duration else 0.0
    avg_shot = round(duration / (n + 1), 2) if duration else None
    return {
        "ok": True,
        "duration_s": round(duration, 3),
        "analysis_fps": rate,
        "threshold": threshold,
        "cuts": cuts,
        "cut_count": n,
        "cuts_per_10s": per_10,
        "avg_shot_s": avg_shot,
        # pacing heuristics (social vertical video): <1.5 cuts/10s slow, >6 fast
        "pacing": "fast" if per_10 > 6 else ("slow" if per_10 < 1.5 and n >= 0 else "moderate"),
        "tool": "pyav+numpy",
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--threshold", type=float, default=26.0)
    ap.add_argument("--rate", type=float, default=8.0)
    ap.add_argument("--min-gap", type=float, default=0.35)
    args = ap.parse_args()
    try:
        print(json.dumps(analyze(args.video, args.threshold, args.rate, args.min_gap),
                         ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({"ok": False, "errors": [str(exc)]}))
