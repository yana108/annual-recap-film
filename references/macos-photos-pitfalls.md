# macOS Photos, HEIC, HDR & Apple Vision Engineering Guide

Proven fixes for macOS pipeline pitfalls encountered while building annual recap films from multi-thousand-item iCloud Photos libraries.

---

## 1. Active Photos Library Verification

macOS can hold multiple `.photoslibrary` bundles (e.g., an empty secondary test library alongside the user's real library):
- Before exporting via AppleScript, check which library contains the target year's assets by size/Sqlite count, and verify `Photos.app` currently has that exact library open (`open -a Photos "/path/to/Photos Library.photoslibrary"` if needed).

## 2. Fast Zero-Download Survey (`Photos.sqlite` + Local Derivatives)

Do NOT iterate through thousands of items in AppleScript—it hangs or forces slow iCloud downloads. Instead:
- Open `database/Photos.sqlite` read-only (`file:...?mode=ro`, `uri=True`).
- CoreData timestamps are seconds since `2001-01-01T00:00:00Z` (`+978307200` to reach Unix epoch).
- Useful columns on `ZASSET`:
  - `Z_PK`, `ZUUID`, `ZFILENAME`, `ZDIRECTORY`, `ZDATECREATED`, `ZKIND` (`0`=photo, `1`=video), `ZKINDSUBTYPE` (`2`=Live Photo, `10`=Screenshot, `103`=Screen Recording), `ZDURATION`, `ZFAVORITE`, `ZOVERALLAESTHETICSCORE`, `ZCURATIONSCORE`, `ZLATITUDE`, `ZLONGITUDE`, `ZWIDTH`, `ZHEIGHT`, `ZTRASHEDSTATE`, `ZHIDDEN`.
- Local preview JPEGs already sit at `resources/derivatives/masters/<ZDIRECTORY>/<ZUUID>_4_5005_c.jpeg`. Use them to render visual contact sheets in seconds before exporting anything!
- Albums live in `ZGENERICALBUM` joined via `Z_33ASSETS` (note: join column names like `Z_33ALBUMS` / `Z_3ASSETS` can vary slightly across macOS Photos schema versions—inspect `PRAGMA table_info` if a major macOS version changes the integer prefix).

## 3. Reliable Photos.app AppleScript Export

Export only the ~60–100 visually approved assets by `ZUUID`:
- Wrap commands in `with timeout of 900 seconds`.
- **Omit `with using originals`**—letting Photos export rendered compatibility JPEGs/MOVs avoids iCloud stalls on RAW/ProRes files and automatically resolves most edited portrait crops.
- **Keep batches small**: 6–8 photos or 2–3 videos (`2–40s` duration) per AppleScript invocation.
- Always check disk output after each batch so already-exported assets can be skipped on resume.

## 4. The HEIC Decoding Trap

Never pass `.heic` directly to `ffmpeg` or `cv2`:
- `ffmpeg` often decodes only a single 512×512 HEIC tile or the dark HDR gain-map auxiliary image, producing corrupt/black frames.
- **Fix**: Always convert `.heic` using macOS `sips`:
  ```bash
  sips -s format png input.heic --out output.png
  ```
- Note: `sips` writes internal temp files under `/var/folders/...`, which can fail with exit code 13 in strict filesystem sandboxes. Run `sips` outside strict sandbox if blocked.
- Always assert on every decoded PNG: `min(width, height) >= 900` and `mean_pixel_value > 5.0`.

## 5. iPhone 10-bit HDR Video Blowout (`HLG` / `PQ`)

Most modern iPhone `.MOV` videos use 10-bit `arib-std-b67` (HLG) or `smpte2084` (PQ). Naive decoding into 8-bit `yuv420p` blows out highlights and washes skies white.
- **Fix**: Probe `ffmpeg -i src.mov` stderr (or `ffprobe`) for `arib-std-b67` or `smpte2084`. Whenever present, apply tone mapping during clip normalization:
  ```text
  zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p
  ```
- Normalize every clip once to 30fps SDR `yuv420p` (max side matching canvas, e.g., `1440px`) trimmed to its sharpest 3–6s action window so rendering runs at interactive speed.

## 6. EXIF Orientation Consistency

Camera & portrait JPEGs/PNGs often rely on EXIF orientation tags.
- Always call `ImageOps.exif_transpose(img)` immediately after `Image.open(...)` in Python—for thumbnailing, manifest `(w, h)` recording, cutout pre-normalization, and final rendering.
- Run Vision cutouts (`cutout`) on EXIF-transposed RGB PNGs (`<= 1600px` max side) so mask pixel coordinates always match `PIL` `load_photo` crops.

## 7. Apple Vision Foreground Cutouts (`cutout.swift`)

- `VNGenerateForegroundInstanceMaskRequest` requires host Neural Engine XPC access; if running inside a restricted sandbox throws Vision `Code=16`, execute the compiled binary cleanly on host.
- Validate alpha mask coverage (`5% <= mean(alpha > 20) <= 85%`) and visually inspect cutouts over a solid contrast backdrop before compositing.

## 8. Fast Streaming & Iterative Architecture

- Split the timeline into independent chapters (`ch0.mp4 .. chN.mp4`), piping raw `bgr24` numpy frames directly to `ffmpeg` `stdin`.
- Cache rotated/shadowed PIL cards, die-cut stickers, starburst convolution kernels, barrel-distortion `cv2.remap` tables, and vignette masks in memory.
- Concatenate chapters with `-c:v copy` when muxing audio (`-c:a aac -b:a 192k -ar 48000 -movflags +faststart -shortest`). Any single-chapter tweak takes ~30 seconds end-to-end instead of re-rendering the entire movie!
