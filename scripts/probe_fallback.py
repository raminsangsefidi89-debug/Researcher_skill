#!/usr/bin/env python3
"""probe_fallback.py — pure-Python MP4/ISOBMFF metadata probe (no PyAV, no ffmpeg).

Used only when `import av` is unavailable. Parses ftyp/moov/mvhd/tkhd/mdhd/stsd/stts
for container duration, video/audio track dimensions, codec fourcc and approx FPS.
Usage:  python probe_fallback.py <video-file.mp4|mov|m4v>
Output: JSON on stdout (same top-level shape as probe.py, tool="pure-python").
Not a full parser: covers progressive MP4/MOV with a moov at any offset. If moov is
missing (rare fragmented streams), returns ok=false with a clear error.
"""
import json
import os
import struct
import sys

CONTAINERS = {b"moov", b"trak", b"mdia", b"minf", b"stbl", b"edts", b"udta", b"meta"}


def _boxes(buf, start, end):
    """Yield (type, payload_start, payload_end) for boxes in [start, end)."""
    pos = start
    while pos + 8 <= end:
        size, typ = struct.unpack(">I4s", buf[pos:pos + 8])
        header = 8
        if size == 1:  # 64-bit size
            if pos + 16 > end:
                break
            size = struct.unpack(">Q", buf[pos + 8:pos + 16])[0]
            header = 16
        elif size == 0:  # extends to end
            size = end - pos
        if size < header:
            break
        yield typ, pos + header, min(pos + size, end)
        pos += size


def _find(buf, start, end, typ, depth=0):
    """Depth-first search for first box of given type; return (payload_start, payload_end)."""
    if depth > 8:
        return None
    for t, s, e in _boxes(buf, start, end):
        if t == typ:
            return s, e
        if t in CONTAINERS or t == b"moof":
            r = _find(buf, s, e, typ, depth + 1)
            if r:
                return r
    return None


def _mvhd(buf, s, e):
    ver = buf[s]
    if ver == 1:
        timescale = struct.unpack(">I", buf[s + 20:s + 24])[0]
        duration = struct.unpack(">Q", buf[s + 24:s + 32])[0]
    else:
        timescale = struct.unpack(">I", buf[s + 12:s + 16])[0]
        duration = struct.unpack(">I", buf[s + 16:s + 20])[0]
    return (duration / timescale) if timescale else None


def _tkhd_wh(buf, s, e):
    ver = buf[s]
    # payload starts with full-box header (ver+flags = 4).
    # v0: 4 + 20 (cre,mod,tid,res,dur) + reserved 8 + 4*2 + matrix 36 = 76
    # v1: 4 + 32 (cre8,mod8,tid4,res4,dur8) + reserved 8 + 4*2 + matrix 36 = 88
    off = s + (88 if ver == 1 else 76)  # width/height are last two 16.16 fixed ints
    if off + 8 > e:
        return None, None
    w = struct.unpack(">I", buf[off:off + 4])[0] / 65536.0
    h = struct.unpack(">I", buf[off + 4:off + 8])[0] / 65536.0
    return round(w), round(h)


def _mdhd(buf, s, e):
    ver = buf[s]
    if ver == 1:
        timescale = struct.unpack(">I", buf[s + 20:s + 24])[0]
        duration = struct.unpack(">Q", buf[s + 24:s + 32])[0]
    else:
        timescale = struct.unpack(">I", buf[s + 12:s + 16])[0]
        duration = struct.unpack(">I", buf[s + 16:s + 20])[0]
    return timescale, duration


def _hdlr_type(buf, s, e):
    # full box: version+flags(4) + pre_defined(4) + handler_type(4)
    if s + 12 > e:
        return None
    return buf[s + 8:s + 12]


def _stsd_codec(buf, s, e):
    if s + 16 > e:
        return None
    # full box(4) + entry_count(4) + sample entry: size(4)+format(4)
    n = struct.unpack(">I", buf[s + 4:s + 8])[0]
    if n < 1 or s + 16 > e:
        return None
    return buf[s + 12:s + 16].decode("latin-1")


def probe(path):
    out = {"file": os.path.abspath(path), "ok": True, "errors": [], "tool": "pure-python"}
    if not os.path.isfile(path):
        return {"file": path, "ok": False, "errors": ["file not found"], "tool": "pure-python"}
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        buf = f.read()

    # top-level scan for moov (handles moov before/after mdat)
    moov = None
    for t, s, e in _boxes(buf, 0, len(buf)):
        if t == b"moov":
            moov = (s, e)
            break
    if not moov:
        return {"file": os.path.abspath(path), "ok": False,
                "errors": ["moov box not found (fragmented MP4 unsupported by fallback probe)"],
                "tool": "pure-python"}
    ms, me = moov

    duration = None
    r = _find(buf, ms, me, b"mvhd")
    if r:
        try:
            duration = _mvhd(buf, *r)
        except Exception:
            pass

    out["format"] = {
        "format_names": ["mp4"],
        "duration_s": round(duration, 3) if duration else None,
        "size_bytes": size,
        "bit_rate": int(size * 8 / duration) if duration else None,
        "metadata": {},
    }

    streams = []
    for t, ts, te in _boxes(buf, ms, me):
        if t != b"trak":
            continue
        h = _find(buf, ts, te, b"hdlr")
        handler = _hdlr_type(buf, *h) if h else None
        st = {"index": len(streams), "type": None, "codec": None,
              "time_base": None, "duration_s": None, "bit_rate": None}
        m = _find(buf, ts, te, b"mdhd")
        timescale = mdur = None
        if m:
            try:
                timescale, mdur = _mdhd(buf, *m)
            except Exception:
                pass
        if timescale and mdur:
            st["duration_s"] = round(mdur / timescale, 3)
        sd = _find(buf, ts, te, b"stsd")
        codec4 = _stsd_codec(buf, *sd) if sd else None
        if handler == b"vide":
            st["type"] = "video"
            st["codec"] = codec4
            w = hgt = None
            tk = _find(buf, ts, te, b"tkhd")
            if tk:
                try:
                    w, hgt = _tkhd_wh(buf, *tk)
                except Exception:
                    pass
            st.update({"width": w, "height": hgt, "avg_fps": None, "rotation_deg": None})
            if w and hgt:
                from math import gcd
                g = gcd(w, hgt)
                st["aspect"] = f"{w // g}:{hgt // g}"
                st["aspect_num"] = round(w / hgt, 4)
            # FPS from stts (delta in timescale units)
            stts = _find(buf, ts, te, b"stts")
            if stts and timescale:
                try:
                    s0, s1 = stts
                    n = struct.unpack(">I", buf[s0 + 4:s0 + 8])[0]
                    total_delta = 0
                    total_count = 0
                    pos = s0 + 8
                    for _ in range(n):
                        if pos + 8 > s1:
                            break
                        sc, delta = struct.unpack(">II", buf[pos:pos + 8])
                        total_count += sc
                        total_delta += sc * delta
                        pos += 8
                    if total_delta and total_count:
                        st["avg_fps"] = round(total_count * timescale / total_delta, 3)
                except Exception:
                    pass
        elif handler == b"soun":
            st["type"] = "audio"
            st["codec"] = codec4
            # AudioSampleEntry layout from entry start: size(4)+format(4)+reserved(6)
            # +data_ref_idx(2)=16, then ver(2) rev(2) vendor(4) channels(2)
            # sample_size(2) comp_id(2) pkt_size(2) sample_rate(4, 16.16 fixed)
            if sd and sd[0] + 36 <= sd[1]:
                try:
                    s_entry = sd[0] + 8  # skip full box(4) + entry_count(4)
                    ver = struct.unpack(">H", buf[s_entry + 16:s_entry + 18])[0]
                    st["channels"] = struct.unpack(">H", buf[s_entry + 24:s_entry + 26])[0]
                    if ver == 1:
                        st["sample_rate"] = int(struct.unpack(">d", buf[s_entry + 32:s_entry + 40])[0])
                    else:
                        st["sample_rate"] = struct.unpack(">I", buf[s_entry + 32:s_entry + 36])[0] >> 16
                except Exception:
                    pass
        else:
            continue
        streams.append(st)

    out["streams"] = streams
    out["has_video"] = any(s["type"] == "video" for s in streams)
    out["has_audio"] = any(s["type"] == "audio" for s in streams)
    if not out["has_video"]:
        out["ok"] = False
        out["errors"].append("no video track found")
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"ok": False, "errors": ["usage: probe_fallback.py <video-file>"]}))
        sys.exit(0)
    print(json.dumps(probe(sys.argv[1]), ensure_ascii=False, indent=2))
