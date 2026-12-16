# Visual Styles & Compositing Catalog

Two proven visual templates are supported. Ask the user or infer from their reference which style fits best. Never mix conflicting design languages randomly.

---

## Style A: 16mm 4:3 Layered Cinema (`1440×1080`, 30fps, BRTHR / *YUKON* Inspired)

Best when the user wants a bold, cool, multi-layered, music-video aesthetic with overlapping cards, depth typography, analog texture, and rhythmic beat cuts.

### Color Grades & Analog Base (`effects_lib.apply_grade`)
- **`GOLDEN_COAST`**: Warm sunlit golden highlights, lifted cool cyan-teal shadows, subtle halation glow—ideal for intros, sunny travel, sunsets, and golden-hour montages.
- **`NEON_CARWASH`**: Deep cobalt/indigo shadows with saturated amber-orange highlights—ideal for night drives, bridges, city lights, concerts, and energetic urban chapters.
- **`BW_16MM`**: High-contrast gritty 16mm monochrome with heavier silver-halide grain—great for crisp 1–2 beat accents and prism blitz sequences.
- **`CLEAN_FILM`**: True-to-life natural skin tones and vibrant outdoor greens with gentle film S-curve and fine grain—always use when glare or heavy color casts would wash out foreground white subjects (e.g., white pets on grass).

### Core Multi-Layer & Filmic Primitives (`effects_lib.py`)
1. **`render_sprocket_flash`**: 4-frame blinding warm-white 16mm leader flash with a rounded left-edge sprocket cutout revealing a live preview of the incoming shot. Place on major beat drops and chapter boundaries.
2. **`render_cutout_depth` (`BG → Giant Type → FG Subject`)**: Composites a `--keep-frame` Apple Vision foreground cutout in front of giant condensed typography (`DIN Condensed Bold`).
   - Adjust `y_frac` (`0.14–0.36`) per portrait so the letters peek legibly above shoulders or behind the subject's crown without disappearing behind the torso.
   - Pass identical `y_bias` to `load_photo` and `load_rgba` so background and foreground cutout align pixel-for-pixel.
3. **`render_drop_stack`**: Live moving clip (dimmed to ~66%) on Layer 0 + up to 5 tilted film-bordered cards (`-7.5°..+6.2°`) with soft drop shadows popping on successive drum hits, optionally accented with a die-cut PNG sticker.
4. **`render_filmstrip_3up`**: Solves portrait photos in 4:3 widescreen cleanly—3 side-by-side `454×700` portrait panels with Kodak 500T edge typography and film sprockets. **Strict rule**: feed original file paths (not pre-cropped 4:3 frames) and strictly portrait (`h >= w`) images.
5. **`render_twin_pip`**: Full-bleed motion backdrop on Layer 0 + two crisp white-bordered `336×448` inset frames popping/swapping on snare hits. Ensure the main subject of the backdrop sits cleanly in the center band (`x = 460..980`) between the two PiPs!
6. **`get_step_print_frame`**: Wong Kar-wai / BRTHR temporal ghost trail blending current frame with 2 lagged frames (`0.58 / 0.27 / 0.15`)—brings running, car rides, bridge drives, and handheld clips to life.
7. **`apply_prism_grid`**: Mirrored faceted light-tile shimmer synchronized to frame phase for night scenes and neon urban sequences.
8. **`apply_double_exposure`**: Soft/screen composite blending moving water, foliage, or city bokeh over moody portraits or scenery. Dim excessively bright backgrounds slightly (`* 0.75`) so overlay faces remain clear.
9. **`add_starburst`**: 4-point diagonal cross-filter flare + warm halation on highlights (`luma > 215`). **Caution**: omit when bright water/sky sits directly behind light typography, or the glare will wash out the text.
10. **`apply_peep_lens` & `render_solar_flash`**: Circular fisheye optical peephole for candid car/window moments; 2-frame solarized negative or acid-green slit smear strictly on heavy drum hits.
11. **`render_uncropped_34_halo`**: Centers a full uncropped `810×1080` vertical video/Live Photo over a heavily blurred, darkened (`× 0.38`) version of itself—mandatory rescue when a vertical finale needs BOTH ground action at bottom and sky/title (`FIN`) at top.
12. **Ending Sequence (`FIN` + Terracotta Slate)**: Golden serif `FIN` fading in over a golden-hour closing shot, followed by a deep terracotta-red (`#8C2318`) end slate with flickering hand-scrawled `Chalkduster` archive credits fading to black.

---

## Style B: 3:4 Vertical Beat-Locked Story (`1080×1440`, 30fps)

Best when the user wants a warm, intimate, phone-native chronological recap set to a melodic vocal track (Chinese or English indie/pop).

- **Canvas**: `1080×1440` (3:4 natural smartphone photo ratio—minimizes cropping on vertical portraits & Live Photos).
- **Rhythmic Pacing**:
  - Match verse cuts to **lyric phrase boundaries & downbeats** (`~1.2–2.2s`).
  - Tighten chorus & upbeat montage cuts to **`~0.5–1.0s`**, mixing static highlights with Live Photo `_3.mov` motion clips and 3–6s trimmed videos so energy never stalls.
- **Signature Framing**:
  - Open with a playful multi-panel split/collage (e.g., 3 stacked Live Photos playing simultaneously).
  - Keep transitions clean (hard beat cuts, crisp 1-beat motion panels) and end on an emotional golden-hour Live Photo or milestone clip.

---

## Strict Visual Anti-Patterns (Never Do These)

1. **NO tacky gradual Ken Burns zoom-in** on plain single photos (`zoompan` drift feels like a default automated slideshow). Use genuine motion (videos, Live Photos, step-print, card stack drops, beat-synced splits).
2. **NO uniform slow 2.5s+ holds** on static photos during rhythmic sections—audiences lose interest immediately.
3. **NO hyperactive chaotic <0.35s random cuts off-beat**—even fast blitzes (`~0.5–0.75s`) must lock to detected onsets/beats.
4. **NO double-cropping** (`portrait → 4:3 → 3:4`) or stuffing horizontal photos into tall portrait panels.
