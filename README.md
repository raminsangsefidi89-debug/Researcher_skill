# instagram-youtube-analysis

یک اسکیل کامل و مستقل برای **تحلیل ویدیو و کاور اینستاگرام و یوتیوب** — فقط با فایل‌های محلی و ابزارهای متن‌باز نصب‌شده از PyPI.

A complete, self-contained agent skill for **analyzing Instagram & YouTube videos and
covers from local files only**. Fully usable offline: no Instagram/YouTube API, no
login, no scraping, no analytics service, and **never an API key or token from the user**.

## What's inside / محتویات

| File | Purpose |
| --- | --- |
| `SKILL.md` | The workflow the agent follows (probe → safe zones → visuals → pacing → audio → loop → cover → report) |
| `REPORT-TEMPLATE.md` | Bilingual (fa/en) scored report template |
| `scripts/probe.py` | Stream/container metadata via PyAV → JSON |
| `scripts/probe_fallback.py` | Pure-Python MP4/MOV parser (works with zero dependencies) |
| `scripts/extract_frames.py` | Frame extraction at hook/mid/end/cut timestamps → JPG |
| `scripts/frame_grid.py` | Labeled contact sheet(s) — review **all frames together** in one image (`--cols`, `--thumb-width`, `--fps`/`--duration` timing metadata, `--out`) |
| `scripts/frame_consistency.py` | Mines the rules constant across frames: persistent static bands (frame coverage), always-active layout zones, consensus palette, safe-zone violation rates, per-frame stats — plus **variable elements** (vivid colors + hue families, e.g. pedestal green→gold→orange). Pure JSON on stdout, readable summary on stderr |
| `scripts/scene_detect.py` | Cut detection + pacing (cuts/10 s) via frame differences |
| `scripts/audio_loudness.py` | BS.1770 loudness (ffmpeg `loudnorm`), RMS fallback |
| `scripts/loop_check.py` | First/last frame seam check for auto-looping Reels/Shorts |
| `scripts/overlay_safezones.py` | Draws approximate Reels/Story/Shorts/thumbnail/grid safe zones onto a frame |
| `config/safezones.json` | Approximate safe-zone fractions (source of truth: repo article `public/articles/safe-zones/index.html`) |
| `examples/SAMPLE-REPORT.md` | A real report produced by running the skill end-to-end |
| `requirements.txt` | `av`, `numpy`, `pillow`, `imageio-ffmpeg` (PyPI only) |

## Quick start / شروع سریع

```bash
cd <repo-root>
python3 -m venv .venv 2>/dev/null || true
.venv/bin/pip install -q -r .agents/skills/instagram-youtube-analysis/requirements.txt

P=.agents/skills/instagram-youtube-analysis/scripts
.venv/bin/python $P/probe.py "my-reel.mp4"
.venv/bin/python $P/extract_frames.py "my-reel.mp4" --out /tmp/frames --times 0,0.5,2,15,29
.venv/bin/python $P/overlay_safezones.py /tmp/frames/t0015.00s.jpg --platform instagram_reels --out /tmp/safe.jpg
.venv/bin/python $P/scene_detect.py "my-reel.mp4"
.venv/bin/python $P/audio_loudness.py "my-reel.mp4"
.venv/bin/python $P/loop_check.py "my-reel.mp4"

# all frames together + rules constant across frames
.venv/bin/python $P/extract_frames.py "my-reel.mp4" --out /tmp/frames --every 1
.venv/bin/python $P/frame_grid.py --frames /tmp/frames --out /tmp/sheet \
  --cols 5 --rows 6 --thumb-width 240 --fps 30 --duration 30
.venv/bin/python $P/frame_consistency.py --frames /tmp/frames --platform instagram_reels \
  > /tmp/consistency.json     # JSON on stdout, readable summary on stderr
```

Then tell the agent: «این ویدیو رو برای اینستاگرام/یوتیوب تحلیل کن» — it follows `SKILL.md`
and returns the scored bilingual report.

## Limits / محدودیت‌ها

- Account metrics (views, watch time, retention, CTR, …) are **not measurable offline**;
  paste your own Insights/YouTube Studio numbers and they are analyzed as
  user-provided data. The skill never asks for API credentials.
- Safe-zone margins are approximate — always confirm in the real in-app preview.
- Duration limits of platforms change; the report states the measured duration and
  flags the official limit as *verify in-app*.

Install path in this repo: `.agents/skills/instagram-youtube-analysis/`
(tracked in git; registered in `AGENTS.md` and `README.md`).
