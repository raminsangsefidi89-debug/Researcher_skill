---
name: instagram-youtube-analysis
description: Complete, self-contained analysis of Instagram Reels/Stories/covers and YouTube Shorts/videos/thumbnails from LOCAL files using bundled Python tools (PyAV, ffmpeg via imageio-ffmpeg, Pillow). Use when the user asks to analyze, review, audit, or score an Instagram or YouTube video, reel, short, cover, or thumbnail, or asks what works/needs fixing before publishing. Never requires API keys, logins, scraping, or any external service — do not ask the user for tokens.
---

# Instagram & YouTube Video Analysis (fully offline)

Analyze a **local** video/image file end-to-end and produce a scored, evidence-based
report for Instagram (Reels, Story, profile-grid cover) and YouTube (Shorts, long-form,
thumbnail). Everything runs inside the repository with pip-installable, open-source
tools. **No Instagram Graph API, no YouTube Data API, no login, no scraping, no
third-party analytics, and never any API key/token/cookie from the user.**

## Hard constraints (never violate)

1. **No external systems.** Do not call instagram.com, graph.facebook.com,
   googleapis.com/youtube, or any analytics SaaS — even if the sandbox allows it.
   Work only from files that already exist locally (user upload, repo assets) and
   from text the user pastes into the chat.
2. **Never ask the user for an API key, access token, cookie, password, or login.**
   If the task seems to need account data, use the *substitute* below instead.
3. **Never invent metrics.** Views, likes, comments, watch time, retention, CTR,
   follower growth and "best time to post" are NOT measurable offline. If the user
   provides their own numbers (screenshot or copy-paste from Instagram Insights /
   YouTube Studio — data they can already see themselves), analyze those numbers as
   *user-provided data* and label them as such. Otherwise state plainly: not measurable
   without platform access.
4. **Honesty.** Separate measured facts (from scripts) from your visual judgment from
   heuristics. If a tool failed or a check was skipped, say so in the report.
5. **Safe zones are approximate.** `config/safezones.json` + the repo article
   `public/articles/safe-zones/index.html` are the source of truth; always tell the
   user to confirm in the real in-app preview before publishing.

## Bootstrap (one time per machine)

```bash
cd <repo-root>
python3 -m venv .venv 2>/dev/null || true          # .venv/ is git-ignored in this repo
.venv/bin/pip install -q -r .agents/skills/instagram-youtube-analysis/requirements.txt
```

Deps: `av` (decode/probe), `numpy` (signal math), `pillow` (frames/overlays),
`imageio-ffmpeg` (bundles a static ffmpeg for loudness). All come from PyPI only.

**Tool ladder** — use the strongest available and say which you used:

| Need | Primary | Fallback |
| --- | --- | --- |
| Metadata probe | `scripts/probe.py` (PyAV) | `scripts/probe_fallback.py` (pure-Python MP4/MOV parser, zero deps) |
| Frame extraction | `scripts/extract_frames.py` | — (requires `av`) |
| All-frames contact sheet | `scripts/frame_grid.py` | manual tile montage with Pillow |
| Cross-frame constant rules | `scripts/frame_consistency.py` (numpy+Pillow) | manual comparison across individually opened frames |
| Scene/cut detection | `scripts/scene_detect.py` | manual spot-check with extracted frames |
| Loudness (BS.1770) | `scripts/audio_loudness.py` (ffmpeg `loudnorm`) | built-in PyAV RMS estimate, labeled *approximate* |
| Loop seam check | `scripts/loop_check.py` | visual first/last frame comparison |
| Safe-zone overlay | `scripts/overlay_safezones.py` | manual reasoning from `config/safezones.json` |

If `import av` fails and pip is unavailable, still deliver: `probe_fallback.py`
metadata + whatever frames you can get, and disclose the reduced coverage.

## Inputs to ask for (and only these)

- Path to the local video/image (or the user drags it into the workspace).
- Optional: platform target (Instagram Reels / Story / grid cover, YouTube Shorts /
  long-form / thumbnail — default: infer from aspect ratio: 9:16 → Reels+Shorts,
  16:9 → YouTube, square → grid cover).
- Optional: the user's caption/title/description/hashtags text (pasted).
- Optional: the user's own exported stats (screenshot or pasted numbers).

## Workflow

Run from `<repo-root>`; write all scratch output to a temp dir (e.g. `/tmp/igyt-<slug>/`),
never into `public/` or `src/`.

### 1. Probe (metadata)

```bash
P=.agents/skills/instagram-youtube-analysis/scripts
.venv/bin/python $P/probe.py "<video>"            # if it fails: probe_fallback.py
```

Record: container/duration/size/bitrate, per-stream codec, resolution, aspect,
fps, rotation, audio sample rate/channels. Derive format verdict:

- Instagram Reels / YouTube Shorts: expect **9:16** (ideally 1080×1920). Other
  ratios get letterbox/black-bar or crop warnings.
- YouTube long-form/thumbnail: **16:9** (thumbnail 1280×720 target).
- **Duration limits change over time** — do not assert a hard limit from memory;
  state the measured duration, name the current official limit as *to be verified*
  (check the platform's official help page only if the user asks; offline default
  is to flag "confirm the current limit in-app").
- Flag missing audio track, variable/odd fps, very low bitrate for its resolution,
  and vertical video with rotation metadata.

### 2. Safe zones (overlay + visual check)

```bash
.venv/bin/python $P/extract_frames.py "<video>" --out /tmp/igyt-<slug>/frames \
  --times 0,0.5,1,2,<mid>,<end-0.1> --every 5
.venv/bin/python $P/overlay_safezones.py /tmp/igyt-<slug>/frames/t0015.00s.jpg \
  --platform instagram_reels --out /tmp/igyt-<slug>/safe-reels.jpg
# platforms: instagram_reels | instagram_story | youtube_shorts | youtube_thumb | instagram_grid_cover
```

Then **actually open the overlay images with your image-reading tool** and judge:
does important text/subject/logo fall into red bands (top/right/bottom = where IG
action rail, caption/audio meta, header sit; YT Shorts title/action rail/desc)?
Does the center-square crop still read (grid cover)? List each collision with the
frame filename and timestamp as evidence.

### 3. Visual quality & content review (by eye, on extracted frames)

Open the sampled frames (hook frames 0/0.5/1/2s, mid, end) and assess:

- **Hook**: do first 1–2 s communicate the topic instantly? Is frame 1 a strong opener?
- **Text**: legibility, contrast, safe margins, no clipping at edges; for Persian
  text check correct font/letterforms and right-to-left shaping (repo fonts:
  Estedad/Ghaitsa/Tempting/InterHp — never substitute random fonts).
- **Brand**: matches RaminArtwork chrome/palette rules in `AGENTS.md`
  (Warm Brass & Cream etc.) when the asset belongs to this site.
- **Overlays**: no fake platform UI, no burned-in captions colliding with real ones.
- **Compression/banding/stutter**: visible macroblocking, torn frames, exposure jumps.

### 3b. Frame-by-frame review — review ALL frames together, then mine the constant rules

Do this on a dense sample (every 0.5–1 s, cap ~30–48 frames):

```bash
P=.agents/skills/instagram-youtube-analysis/scripts
.venv/bin/python $P/extract_frames.py "<video>" --out /tmp/igyt-<slug>/frames --every 1
.venv/bin/python $P/frame_grid.py --frames /tmp/igyt-<slug>/frames \
  --out /tmp/igyt-<slug>/sheet --cols 5 --rows 6 --thumb-width 240 \
  --fps 30 --duration 30        # labeled contact sheet(s); fps/duration are optional
                                 # timing metadata for labels when filenames lack timestamps
.venv/bin/python $P/frame_consistency.py --frames /tmp/igyt-<slug>/frames \
  --platform instagram_reels > /tmp/igyt-<slug>/consistency.json
# ^ stdout = pure structured JSON (pipeable); stderr = readable summary — read both
```

**Step A — visual audit of every frame, side by side.** Open each generated
`sheet*.jpg` with your image-reading tool and go through **every tile** (#, timestamp).
For each frame inventory its elements: subject, all text lines (wording + position),
logo/watermark, colors/palette, price/CTA blocks, overlays, safe-zone collisions,
mid-transition glitches (clipped titles, half-slide cards), and anything that breaks
continuity with neighbouring tiles. Note deviations per frame with its `#`/timestamp.

**Step B — cross-frame constant rules (computed).** Read `consistency.json` and report
the `constants` block as the rules that hold across (nearly) all frames:

- `persistent_static_bands_pct` — row/col ranges with *identical* detail in ≥85% of
  frames (header/footer/watermark bands) + their `frame_coverage`.
- `persistent_active_bands_pct` — layout zones busy in ≥90% of frames (where content
  always sits) even when the content itself changes.
- `static_pixel_fraction` and `consensus_palette` — background/layout/colors that never
  change (colors present in **100%** of frames, e.g. `#0c0c0c`).
- `variable_elements` — **deliberately NOT constant**: `vivid_colors` (present in
  15–85% of frames) and `hue_families` coverage (e.g. `green 13%, warm 70%` = the
  pedestal green→gold→orange progression). Report these as changing elements and
  confirm the progression by eye on the contact sheet.
- `safe_zone_occupancy.violation_rate` — share of frames whose unsafe band exceeds the
  ink threshold (e.g. `top: 0.97` = header collision in 97% of frames).

**Step C — reconcile.** Cross-check A against B: every computed constant must be
confirmed by eye on the sheet, and every visible always-on element should appear in the
constants (or be explained: e.g. present in 96.7% of frames because the very first frame
is the pre-title opener). Report agreements and discrepancies — never paste JSON without
the visual confirmation.

### 4. Pacing / edit structure

```bash
.venv/bin/python $P/scene_detect.py "<video>"      # JSON: cuts, cuts_per_10s, pacing
```

Interpret (heuristic): `fast` (>6 cuts/10s) = high-energy but risk of chaos;
`slow` (<1.5) = may drag for vertical feeds; check whether cuts align with the
narrative and that the hook lands before the first multi-second static stretch.
Extract frames at cut times (`extract_frames.py --cuts cuts.json`) to verify a
detected "cut" isn't a flash/flicker artifact.

### 5. Audio

```bash
.venv/bin/python $P/audio_loudness.py "<video>"
```

- With `ffmpeg-loudnorm`: report integrated LUFS, LRA, true peak (dBTP).
  Social platforms normalize playback; aim roughly around **−14 to −16 LUFS**
  integrated with true peak ≤ **−1 dBTP** (voice-over content may sit quieter) —
  present as guidance, not a platform guarantee.
- `pyav-rms-approx`: label clearly as approximate dBFS, not LUFS.
- No audio stream → say so; check whether the format expects sound (Reels with
  voice-over missing is a P0 issue).
- If frames suggest burned-in captions but audio exists, note that captions must
  also exist as platform captions for sound-off viewing.

### 6. Loop seam (Reels/Shorts auto-loop)

```bash
.venv/bin/python $P/loop_check.py "<video>"
```

`visible-jump` → recommend matching the end frame to the opening (cut or crossfade)
or ending on a deliberate hold; `seamless` → note as a strength. Always eyeball the
first/last frames you already extracted to confirm the heuristic.

### 7. Cover / thumbnail

- **Instagram grid cover**: run `overlay_safezones.py … --platform instagram_grid_cover`
  on the cover (`--platform instagram_grid_cover` draws the center square); face/title
  must survive the square crop; also check the first frame if no custom cover exists.
- **YouTube thumbnail** (user-provided image): target 16:9 (1280×720), text inside
  5% margins (`youtube_thumb` overlay), and **legibility at 120–180 px preview width**
  (repo rule) — downscale and look at it.
- Do not invent a thumbnail; analyze only files provided.

### 8. Text/SEO pass (only for text the user pasted)

- Instagram caption: hook line, line breaks, CTA, hashtag mix (≤30; few > broad),
  no policy-violating claims.
- YouTube title ≤ ~70 chars with the keyword early; description with the first
  2 lines carrying the pitch; if the user pastes chapters, verify timestamps are
  monotonic and inside the probed duration.
- Never fetch the live post/page to verify — analyze the text as given.

### 9. Report

Fill `REPORT-TEMPLATE.md` (bilingual fa/en). Requirements:

- Measured-facts table straight from `probe.py` (with tool name).
- Findings as **P0 (blocks publish) / P1 (should fix) / P2 (polish)**, each with
  evidence: file path + timestamp or JSON field.
- Score **X/N** over this rubric (state N explicitly): format & duration · safe zones ·
  hook (0–2 s) · text/typography · pacing · audio · loop · cover/thumbnail ·
  brand consistency · accessibility (captions/reduced-motion for web reuse).
- A "Not measurable offline" section listing the account metrics you did NOT
  calculate and what the user can paste instead.
- Name the platform target and remind: confirm safe zones + current duration
  limits in the real app before publishing.

## What you CANNOT get without a platform API (say this out loud in reports)

Views/impressions, likes/comments/shares counts, watch time, retention curves,
click-through rate, follower demographics, revenue, and best posting times.
Substitute: ask the user to paste numbers/screenshots **they already see** in
Instagram Insights / YouTube Studio, then analyze those as user-provided data.
Still never ask for API credentials.

## Demo & regression

`examples/SAMPLE-REPORT.md` is a real report generated from
`public/projects/hair-prices/reel-1080x1920.mp4` — re-run the workflow on that file
after changing any script to confirm the pipeline still works end-to-end.
