#!/usr/bin/env python3
"""audio_loudness.py — loudness of a local video/audio file -> JSON.

Primary path: ffmpeg bundled with the `imageio-ffmpeg` pip package runs the
ITU-R BS.1770 `loudnorm` filter in scan mode (integrated LUFS, LRA, true peak).
Fallback path: pure PyAV decode + RMS estimate (clearly labeled approximate).
No network / no API / no user keys.
Usage: python audio_loudness.py <file>
"""
import json
import os
import re
import shutil
import subprocess
import sys


def _ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which("ffmpeg")


def _loudnorm_ffmpeg(path, ffmpeg):
    # -hide_banner keeps stderr parseable; loudnorm in scan mode prints a JSON block
    cmd = [ffmpeg, "-hide_banner", "-i", path, "-map", "0:a:0?",
           "-af", "loudnorm=print_format=json", "-f", "null", "-"]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    err = proc.stderr or ""
    blocks = re.findall(r"\{[^{}]*\"input_i\"[^{}]*\}", err, re.S)
    if not blocks:
        return None
    data = json.loads(blocks[-1])

    def f(x, default=None):
        try:
            v = float(x)
            return v if v != float("-inf") else default
        except (TypeError, ValueError):
            return default
    return {
        "ok": True,
        "tool": "ffmpeg-loudnorm",
        "integrated_lufs": f(data.get("input_i")),
        "loudness_range_lu": f(data.get("input_lra")),
        "true_peak_dbtp": f(data.get("input_tp")),
        "threshold_lufs": f(data.get("input_thresh")),
        "raw": data,
    }


def _rms_pyav(path):
    import av
    import numpy as np
    container = av.open(path)
    if not container.streams.audio:
        container.close()
        return {"ok": False, "errors": ["no audio stream"], "tool": "pyav-rms"}
    peak = 0.0
    sumsq = 0.0
    n = 0
    for frame in container.decode(audio=0):
        arr = frame.to_ndarray()
        if arr.dtype.kind == "i":
            maxv = float(np.iinfo(arr.dtype).max)
            arr = arr.astype("float64") / maxv
        else:
            arr = arr.astype("float64")
        # to_ndarray for audio: shape (channels, samples) for packed formats
        if arr.ndim == 1:
            arr = arr[None, :]
        sumsq += float((arr ** 2).sum())
        n += arr.size
        peak = max(peak, float(np.abs(arr).max()))
    container.close()
    if not n:
        return {"ok": False, "errors": ["empty audio"], "tool": "pyav-rms"}
    rms = (sumsq / n) ** 0.5
    dbfs = 20 * float(np.log10(max(rms, 1e-12)))
    peak_db = 20 * float(np.log10(max(peak, 1e-12)))
    return {
        "ok": True,
        "tool": "pyav-rms-approx",
        "approximate": True,
        "rms_dbfs": round(dbfs, 2),
        "peak_dbfs": round(peak_db, 2),
        "note": "RMS/peak estimate, NOT BS.1770 LUFS — install imageio-ffmpeg for true LUFS",
    }


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"ok": False, "errors": ["usage: audio_loudness.py <file>"]}))
        return
    path = sys.argv[1]
    if not os.path.isfile(path):
        print(json.dumps({"ok": False, "errors": ["file not found: " + path]}))
        return
    ffmpeg = _ffmpeg_exe()
    ffmpeg_err = "loudnorm produced no JSON output"
    if ffmpeg:
        try:
            res = _loudnorm_ffmpeg(path, ffmpeg)
            if res:
                print(json.dumps(res, ensure_ascii=False, indent=2))
                return
        except Exception as exc:
            ffmpeg_err = str(exc)
    else:
        ffmpeg_err = "no ffmpeg binary available"
    try:
        res = _rms_pyav(path)
        res.setdefault("errors", []).append("loudnorm failed: " + ffmpeg_err)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(json.dumps({"ok": False, "errors": [str(exc)]}))


if __name__ == "__main__":
    main()
