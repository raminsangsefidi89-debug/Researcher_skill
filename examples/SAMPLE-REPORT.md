# Report: hair-prices reel — Instagram Reels analysis (SAMPLE)

> تحلیل اینستاگرام — نمونهٔ گزارش واقعی تولیدشده با همین اسکیل
> Generated offline with `instagram-youtube-analysis` skill · no API keys used

## 1. Target platform / پلتفرم هدف

- Platform: **Instagram Reels** (inferred from 9:16 · user can override to YouTube Shorts — same checks apply)
- File: `public/projects/hair-prices/reel-1080x1920.mp4` · analyzed with the skill's own scripts

## 2. Measured facts — probe (measured, not guessed)

| Field | Value |
| --- | --- |
| Tool | `scripts/probe.py` (pyav 18.1.1) |
| Container / duration | mp4 (isom) · **30.000 s** · 10,151,823 B · ~2.71 Mbps |
| Resolution / aspect / fps | **1080 × 1920 · 9:16 · 30 fps** (900 frames) |
| Video codec | h264 (High), yuv420p, SAR 1:1, no rotation |
| Audio | **none — no audio stream in the file** |
| Fallback probe | `probe_fallback.py` agrees: 1080×1920, 9:16, 30 fps, 30 s |

## 3. Findings — یافته‌ها

- **P0 — no audio track.** Reels published silent lose voice-over/music context; if this
  edit is intended to have sound, the export is missing it. If intentionally visual-only,
  add a music bed in-app or confirm sound-off design with burned-in captions.
  *(evidence: `probe.py` → `"has_audio": false`)*
- **P1 — top header text sits inside the Reels top UI band.** `NEGATIVE · HAIR PRICE INDEX`
  and `40 COUNTRIES` live within the top 10% of the frame, where the account name and
  progress UI overlay. *(evidence: `overlay-reels.jpg` @ t=15.0 s, top band 0–192 px)*
- **P1 — lower price lines enter the caption/audio metadata band.** On country cards the
  secondary conversions (`≈ ¥107 · ₱1,338`, `≈ 4.63M Toman`) fall below the green safe
  line (bottom 28%) and may sit under the caption block. The primary figure (`$16 / 100 g`)
  stays inside the safe area. *(evidence: `overlay-reels.jpg` @ t=15.0 s; frame t=5.40 s)*
- **P2 — loop seam not matched.** First vs last frame mean-abs-diff **61.65**,
  histogram intersection **0.41** → `visible-jump`: the reel ends on a different country
  card than it opens with, so the auto-loop jump is noticeable. *(evidence: `loop_check.py`)*
- **P2 — extreme montage pacing is a deliberate style, but the first 0.5 s carries no
  title.** Frame 0 is the animated strands only; the question title ("HOW MUCH IS
  100 grams of hair?") lands by 0.5 s — acceptable, but a 1-frame title lockup would
  harden the hook. *(evidence: frames t=0.00 s, t=0.50 s)*

Strengths (do not "fix"): correct 1080×1920/9:16 delivery, clean high-contrast
typography, consistent art direction, fast card rhythm (see §5) suits the format.

## 4. Safe zones — نواحی امن (approximate; confirm in-app)

- Overlay used: `instagram_reels` (+ `instagram_grid_cover` on `projects/hair-prices/cover.jpg`).
- Collisions: top header band (all frames), secondary price lines on country cards (from ~t=5 s).
- Reminder: margins are approximate (`config/safezones.json` → `public/articles/safe-zones/index.html`);
  check the real preview before publishing.

## 5. Frame-by-frame review (all frames together) — بازبینی تک‌تک فریم‌ها

- Contact sheet: `sheet.jpg` — **30 frames** (1 s sampling), 5×6 tiles, each labeled `#` + timestamp; every tile reviewed side by side.
- Deviant frames: `#01 t=0.00s` pre-title opener (no header — explains the 96.7% coverage below);
  `#07–#10 t=6–9s` mid-transition tiles with half-clipped country titles (`ANMAR`, `STAN`, `MBODIA`,
  `DONESIA`) — the 1 s sample lands inside slide transitions.
- Elements constant across tiles (by eye): header line top, country name top-third, line-art portrait
  center, price block bottom-left, dark background — matches §6.

## 6. Cross-frame constant rules — قوانینی که در همه فریم‌ها یکسان‌اند

From `frame_consistency.py` (30 frames), confirmed on the contact sheet (Step C):

| Rule | Value | Confirmed on sheet? |
| --- | --- | --- |
| Persistent static band (rows) | **3.5–4.7%**, coverage **0.967** | ✔ `NEGATIVE · HAIR PRICE INDEX / 40 COUNTRIES` in all tiles except #01 |
| Persistent active layout zone (rows) | **40.5–48.7%**, coverage 0.967 | ✔ subject/portrait always mid-frame |
| Static pixel fraction | 0.043 | ✔ only background/layout truly never change |
| Consensus palette | `#0c0c0c` @ 1.0 | ✔ near-black canvas constant |
| Safe-zone violation rate | top **0.97** · bottom **0.90** · right 0.53 · left 0.50 | ✔ header in top band (all but #01); price block bottom-left in bottom/left bands |
| Variable elements (computed) | `vivid_colors`: `#d09030` 20%, `#d07030` 20% · `hue_families`: **warm 70%**, **green 13%** | ✔ pedestal green (#07–10) → gold (#11–25) → orange-red (#26–30) progression visible on sheet |

## 7. Pacing / audio / loop — ریتم، صدا، لوپ

- Cuts: **53** · per 10 s: **17.67** · avg shot **0.56 s** · pacing: **fast**
  (`scene_detect.py`) — consistent with a 40-country card montage (~0.75 s/card); the
  rapid sequence is content, not an artifact (verified on frames t=5.40 s / t=6.40 s).
- Loudness: **no audio stream** (`audio_loudness.py` → "no audio stream"); nothing to measure.
- Loop seam: **visible-jump** (`loop_check.py`: MAE 61.65, hist 0.41).

## 8. Visual & content review (by eye) — بازبینی بصری

- Hook (first 1–2 s): animated 100 g strands + title by 0.5 s — strong visual opener; question format works.
- Text/typography: display serif for country names and price figures reads well at
  phone size; no Persian text in this asset (N/A); no edge clipping observed.
- Brand/palette: consistent dark obsidian + green/gold accents across cards.
- Compression/artifacts: none visible in sampled frames (2.7 Mbps at 1080p is adequate).

## 9. Caption / title / SEO (only user-pasted text)

- Not provided — skipped (no live-post fetching, per skill constraints).

## 10. Not measurable offline — چیزی که بدون API قابل اندازه‌گیری نیست

Views, likes, comments, shares, watch time, retention, CTR, follower growth, best
posting time — **not computed**. Paste your own Insights numbers (screenshot or text)
and they will be analyzed as user-provided data. No API key is ever required.

## 11. Score — امتیاز

**7/10** over: format & duration · safe zones · hook · text · pacing · audio · loop · cover · brand · accessibility.

| Check | Result |
| --- | --- |
| Format & duration | ✔ 1080×1920 9:16, 30 s (confirm current Reels limit in-app) |
| Safe zones | ✘ top header + lower price lines in UI bands (P1) |
| Hook | ✔ title by 0.5 s |
| Text/typography | ✔ |
| Pacing | ✔ deliberately fast, verified as content |
| Audio | ✘ missing track (P0) |
| Loop | ✘ visible jump (P2) |
| Cover/grid crop | ✔ center subject survives square crop (checked) |
| Brand | ✔ |
| Accessibility | ➖ no speech to caption; visual-only piece |

## 12. Prioritized fix list — فهرست اقدامات

1. Decide audio: export with the intended sound track, or explicitly design for
   sound-off (music in-app + captions) — P0.
2. Move the header line (`NEGATIVE · HAIR PRICE INDEX / 40 COUNTRIES`) below the top
   10% band or accept partial overlap after checking the in-app preview — P1.
3. Lift secondary currency conversions above the bottom 28% band (or shorten the card
   footer) — P1.
4. End on the opening frame's state (or a matching hold) to clean the loop seam — P2.
