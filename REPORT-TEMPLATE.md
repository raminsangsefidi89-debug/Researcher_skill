# Report: <asset name> — Instagram / YouTube analysis

> تحلیل اینستاگرام و یوتیوب — گزارش تحلیل ویدیو/کاور
> Generated offline with `instagram-youtube-analysis` skill · no API keys used

## 1. Target platform / پلتفرم هدف

- Platform: <Instagram Reels / Story / grid cover · YouTube Shorts / long-form / thumbnail> (inferred from <ratio> / stated by user)
- File: `<path>` · analyzed at `<YYYY-MM-DD>`

## 2. Measured facts — probe (measured, not guessed) — واقعیت‌های اندازه‌گیری‌شده

| Field | Value |
| --- | --- |
| Tool | `probe.py` (pyav) / `probe_fallback.py` (pure-python) |
| Container / duration | … |
| Resolution / aspect / fps | … |
| Video codec / bitrate | … |
| Audio (codec, rate, channels, LUFS, TP) | … / none |
| Rotation | … |

## 3. Findings — یافته‌ها (P0/P1/P2)

- **P0 — blocks publish:** … *(evidence: sheet #n / consistency.json field)*
- **P1 — should fix:** …
- **P2 — polish:** …

## 4. Safe zones — نواحی امن (approximate; confirm in-app)

- Overlay used: `<platform>` · collisions: <list with sheet # / timestamps>
- Reminder: margins are approximate (`config/safezones.json` → `public/articles/safe-zones/index.html`); check the real preview before publishing.

## 5. Frame-by-frame review (all frames together) — بازبینی تک‌تک فریم‌ها

- Contact sheet(s): `<path>/sheet.jpg` (N frames, tile # = timestamp).
- Per-frame element audit (subject / text / logo / colors / overlays / glitches) —
  at minimum list every **deviant** frame with its `#` and timestamp, e.g.:
  - `#01 t=0.00s` — pre-title opener, no header yet (explains 96.7% coverage).
  - `#07 t=6.00s` — mid-transition: country title half-clipped (`ANMAR`).
  - …
- Elements constant across the tiles (seen with the eye): …

## 6. Cross-frame constant rules — قوانینی که در همه فریم‌ها یکسان‌اند

From `frame_consistency.py` (`constants` block), confirmed visually per Step C:

| Rule | Value | Confirmed on sheet? |
| --- | --- | --- |
| Persistent static band (rows, top→bottom) | e.g. 3.5–4.7% @ coverage 0.967 | ✔ header line in all but #01 |
| Persistent active layout zone | e.g. 40.5–48.7% | ✔ portrait/subject always mid-frame |
| Static pixel fraction | … | … |
| Consensus palette (constant colors) | … | … |
| Safe-zone violation rate (top/right/bottom/left) | … | … |
| Variable elements (computed `variable_elements`: `vivid_colors` + `hue_families`) | e.g. warm 70%, green 13% → pedestal green→gold→orange progression | ✔ from sheet |

## 7. Pacing / audio / loop — ریتم، صدا، لوپ

- Cuts: <n> · per 10 s: <x> · pacing: <fast|moderate|slow> (`scene_detect.py`)
- Loudness: <LUFS / TP / LRA> (`ffmpeg-loudnorm`) or `<approx>` — guidance −14…−16 LUFS, TP ≤ −1 dBTP
- Loop seam: <seamless | likely-ok | visible-jump> (`loop_check.py`)

## 8. Visual & content review (by eye) — بازبینی بصری

- Hook (first 1–2 s): …
- Text/typography (incl. Persian shaping/fonts): …
- Brand/palette consistency: …
- Compression/artifacts: …

## 9. Caption / title / SEO (only user-pasted text) — متن ارسالی کاربر

…

## 10. Not measurable offline — چیزی که بدون API قابل اندازه‌گیری نیست

Views, likes, comments, watch time, retention, CTR, demographics, best posting time — **not computed**. Paste your own Insights/YouTube Studio numbers (screenshot or text) and they will be analyzed as user-provided data. No API key is ever required.

## 11. Score — امتیاز

**<X>/<N>** over: format & duration · safe zones · frame-by-frame consistency · hook · text · pacing · audio · loop · cover/thumb · brand · accessibility.
(N stated explicitly; deductions listed above.)

## 12. Prioritized fix list — فهرست اقدامات

1. …
2. …
