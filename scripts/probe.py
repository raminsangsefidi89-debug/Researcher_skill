#!/usr/bin/env python3
"""probe.py — stream/container metadata for a local video file -> JSON on stdout.

Uses PyAV only. No network, no API keys, no external services.
Usage:  python probe.py <video-file>
Exit 0 always (JSON carries ok=true/false).
"""
import json
import os
import sys


def _rotation_of(stream):
    """Best-effort display rotation in degrees (0/90/180/270 or None)."""
    try:
        rot = getattr(stream.codec_context, "display_rotation", None)
        if rot is not None:
            return int(rot) % 360
    except Exception:
        pass
    try:
        for sd in stream.side_data:
            name = str(getattr(sd, "type", "")).lower()
            if "display" in name and "matrix" in name:
                # side data payload: 3x3 int32 matrix; rotation is atan2(-m01, m00)
                import struct
                data = bytes(sd.data)
                if len(data) >= 36:
                    m = struct.unpack("<9i", data[:36])
                    import math
                    deg = math.degrees(math.atan2(-m[1], m[0]))
                    return int(round(deg)) % 360
    except Exception:
        pass
    return None


def probe(path):
    out = {"file": os.path.abspath(path), "ok": True, "errors": [], "tool": "pyav"}
    if not os.path.isfile(path):
        return {"file": path, "ok": False, "errors": ["file not found"], "tool": "pyav"}
    try:
        import av
    except ImportError:
        return {"file": path, "ok": False, "errors": ["python module 'av' not installed"], "tool": "pyav"}

    try:
        container = av.open(path)
    except Exception as exc:  # unreadable/corrupt
        return {"file": os.path.abspath(path), "ok": False, "errors": [str(exc)], "tool": "pyav"}

    with container:
        fmt = container.format
        dur = container.duration / 1_000_000 if container.duration else None
        out["format"] = {
            "format_names": [n.strip() for n in fmt.name.split(",") if n.strip()],
            "long_name": fmt.long_name,
            "duration_s": round(dur, 3) if dur else None,
            "size_bytes": os.path.getsize(path),
            "bit_rate": container.bit_rate,
            "metadata": {k: v for k, v in (container.metadata or {}).items()},
        }
        streams = []
        for s in container.streams:
            info = {
                "index": s.index,
                "type": s.type,
                "codec": s.codec_context.name if s.codec_context is not None else None,
                "codec_long": getattr(s.codec_context, "codec", None) and s.codec_context.codec.long_name,
                "time_base": str(s.time_base) if s.time_base else None,
                "duration_s": round(float(s.duration * s.time_base), 3) if (s.duration and s.time_base) else None,
                "bit_rate": s.bit_rate,
            }
            if s.type == "video":
                cc = s.codec_context
                w, h = cc.width, cc.height
                info.update({
                    "width": w,
                    "height": h,
                    "pixel_format": str(cc.pix_fmt) if cc.pix_fmt else None,
                    "avg_fps": float(s.average_rate) if s.average_rate else None,
                    "base_fps": float(s.base_rate) if s.base_rate else None,
                    "frames": s.frames or None,
                    "rotation_deg": _rotation_of(s),
                    "sample_aspect_ratio": str(s.sample_aspect_ratio) if s.sample_aspect_ratio else None,
                })
                if w and h:
                    from math import gcd
                    g = gcd(w, h)
                    info["aspect"] = f"{w // g}:{h // g}"
                    info["aspect_num"] = round(w / h, 4)
            elif s.type == "audio":
                cc = s.codec_context
                info.update({
                    "sample_rate": cc.sample_rate,
                    "channels": cc.channels,
                    "channel_layout": cc.layout.name if cc.layout else None,
                    "sample_format": str(cc.format.name) if cc.format else None,
                })
            streams.append(info)
        out["streams"] = streams
        out["has_video"] = any(s["type"] == "video" for s in streams)
        out["has_audio"] = any(s["type"] == "audio" for s in streams)
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"ok": False, "errors": ["usage: probe.py <video-file>"]}))
        sys.exit(0)
    print(json.dumps(probe(sys.argv[1]), ensure_ascii=False, indent=2))
