---
name: annual-recap-film
description: >-
  Creates cinematic, beat-synced annual recap and highlight-reel videos from a
  user's macOS Photos library (Favorites or full-year archive) with Apple Vision
  subject cutouts, multi-layered 16mm/BRTHR collage compositions, HDR-to-SDR
  color management, and mandatory visual framing QA. Use when the user asks to
  edit or generate a year-in-review video, annual photo/video montage, personal
  documentary reel, or beat-synced music video from their Photos library.
---

# Annual Recap Film

Turn a year of macOS Photos moments into a beat-locked, multi-layered film—combining automated library curation, Apple Vision foreground cutouts, analog 16mm compositing, and strict visual QA without cheesy slideshow templates or awkward auto-crops.

## Architecture & Bundled Assets

- Styles & effect specs: [visual-styles.md](./references/visual-styles.md)
- Curation, privacy & framing laws: [curation-and-framing-rules.md](./references/curation-and-framing-rules.md)
- macOS Photos, HEIC, HDR & Vision engineering guide: [macos-photos-pitfalls.md](./references/macos-photos-pitfalls.md)
- Reusable tools in [scripts/](./scripts/):
  - [survey_photos.py](./scripts/survey_photos.py) — zero-download sqlite survey & contact-sheet builder
  - [export_and_prep.py](./scripts/export_and_prep.py) — batched Photos export, HEIC `sips` decode, HDR→SDR normalization & framing guide sheets
  - [analyze_bgm.py](./scripts/analyze_bgm.py) — loudness normalization & beat/energy envelope extraction
  - [cutout.swift](./scripts/cutout.swift) — macOS Vision foreground instance mask extractor
  - [effects_lib.py](./scripts/effects_lib.py) — cached 16mm/BRTHR multi-layer compositing primitives & zero-repeat validator

## Workflow

### Phase 0: Discovery & Creative Brief
Establish these five decisions before querying media (infer from user prompt; ask only if unanswered):
1. **Year & Scope**: Target year (e.g., `2026`) and whether to restrict to Favorites (`ZFAVORITE = 1`) or curate across the **entire non-screenshot library** (`ZKINDSUBTYPE NOT IN (10, 103)`).
2. **Protagonist & Personal Narrative**: Who is the protagonist (user's appearance across contact sheets), who are recurring co-stars (partner, pet, close friends), and key life chapters (cities visited, hobbies, milestones).
3. **Soundtrack**: Song choice or target language/mood + optional reference MV URL.
4. **Visual Direction** (see [visual-styles.md](./references/visual-styles.md)):
   - **Style A — 16mm 4:3 Layered Cinema (`1440×1080`, 30fps)**: Analog film LUTs, sprocket-window flashes, Vision cutout behind giant typography, tilted card drop-stacks, twin PiP, 3-up filmstrips, step-print trails, prism shimmer, double exposure, `FIN` + terracotta end card.
   - **Style B — 3:4 Vertical Beat-Locked Story (`1080×1440`, 30fps)**: Chronological narrative locked to lyric phrases & downbeats, multi-panel opening collage, clean borders, Live Photo finale.

### Phase 1: Toolchain & Audio Prep
1. Verify `ffmpeg` (with `libx264`, `zscale`), `python3` (`PIL`, `cv2`, `numpy`, `scipy`), and compile `scripts/cutout.swift` (`swiftc -O scripts/cutout.swift -o ./bin/cutout`).
2. Obtain the soundtrack (user file or audio stream) and run [analyze_bgm.py](./scripts/analyze_bgm.py) to produce normalized `-14 LUFS` 48kHz stereo `bgm.wav` and `beats.json` (BPM, onset peaks, 2s RMS profile).

### Phase 2: Read-Only Survey & Visual Contact-Sheet Curation
1. Run [survey_photos.py](./scripts/survey_photos.py) against `Photos.sqlite` (`mode=ro`). It builds contact sheets directly from local `_4_5005_c.jpeg` derivative thumbnails—no iCloud download wait.
2. **Inspect every contact sheet visually** before exporting any original file:
   - Strictly exclude ID cards, passports, 1-inch studio ID photos, phone/chat/finance screenshots, text slides, and blurry accidental shots.
   - Confirm who the protagonist is vs. friends; reserve solo hero cutout slots strictly for the protagonist (or their pet).
   - Ensure outfit/location variety so same-day burst shots never appear back-to-back.

### Phase 3: Export, Convert HEICs, Normalize Videos & Generate Cutouts
1. Write selected PKs into `selected.json` and run [export_and_prep.py](./scripts/export_and_prep.py):
   - Exports in small batches via `Photos.app` AppleScript (`with timeout of 900 seconds`, omitting `with using originals`).
   - Converts `.heic` strictly via `sips -s format png` (never `ffmpeg` directly on HEIC) and asserts `min(w,h) >= 900` & `mean > 5`.
   - Probes `color_transfer` and applies `zscale + tonemap=hable` HDR→SDR conversion whenever `arib-std-b67` or `smpte2084` is detected, outputting clean 30fps SDR `.mp4` clips.
2. Run `./bin/cutout <in.png> <out_keep.png> --keep-frame` (requires macOS Vision host service) on 8–14 hero protagonist/pet portraits, assert `5% <= alpha_nonzero <= 85%`, and visually inspect a composite cutout contact sheet before using them.

### Phase 4: Mandatory Pre-Render Framing Audit (`y_bias`)
Before writing the timeline script, inspect the uncropped `vids_guide.jpg` sheet (with `25% / 50% / 75%` horizontal lines) generated by [export_and_prep.py](./scripts/export_and_prep.py):
- Every portrait (`h > w`) photo or video cropped into 4:3 defaults to upper-biased cropping, which slices off pets, performers, cars, and lower-body action.
- Measure exact `y_bias` (`0.0` = top .. `1.0` = bottom) for every vertical video & full-bleed pet shot, and pass identical `y_bias` to both `load_photo` and `load_rgba` on cutout layers.
- Never place landscape (`w > h`) photos inside vertical `FILMSTRIP_3UP` panels; load filmstrip & PiP panels directly from source to prevent double-cropping.

### Phase 5: Modular Chapter Rendering & Zero-Repeat Validation
Write the edit timeline importing [effects_lib.py](./scripts/effects_lib.py) and stream each chapter (`ch0.mp4 .. chN.mp4`) directly via stdin to `ffmpeg`:
- Run `verify_unique_plan(...)` before rendering so **0 photos repeat** anywhere in the video and every `FILMSTRIP_3UP` slot is strictly portrait (`h >= w`).
- Never use `% len(list)` modulo wrap on blitz cuts; provide as many unique photos as beats.
- Render chapters independently so single-scene revisions only re-render one ~30s chapter instead of the whole timeline.

### Phase 6: Final Technical & Visual QA Gate
1. Concatenate chapters + mux `bgm.wav`:
   ```bash
   ffmpeg -y -v error -f concat -safe 0 -i concat.txt -i bgm.wav -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 192k -ar 48000 -movflags +faststart -shortest output.mp4
   ```
2. Verify full decode: `ffmpeg -v error -i output.mp4 -f null - && echo DECODE_OK`.
3. Extract a 24–36 frame contact sheet across all chapters and **visually inspect every tile**: verify zero black/corrupt frames, zero upside-down EXIF photos, crisp typography readability (never white text on bright starburst water glare), accurate city/season labels, and full subject visibility. Fix & re-render affected chapters before delivering.

## Golden Rules (Distilled From Real Iterations)
- **Zero cheesy Ken Burns**: Avoid slow gradual zoom-ins on flat static photos; use real video motion, Live Photos, step-print trails, beat-synced card stacks, and 3-up filmstrips.
- **No double-cropping**: Never crop a vertical portrait to 4:3 and then re-crop to 3:4 inside a filmstrip or PiP panel.
- **Uncropped 3:4 rescue**: For an essential vertical Live Photo where both the subject at the bottom and sky/title at the top matter, center the full `3:4` gate (`render_uncropped_34_halo`) over a soft darkened ambient blur of the frame.
- **Protagonist discipline**: Friends belong in group shots, rapid flashes, or collage stacks—not giant solo cutout titles unless requested.
- **Safe labels**: Double-check GPS before printing any city name; prefer seasonal tags (`WINTER 2026`) unless the exact month is verified.
