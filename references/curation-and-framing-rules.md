# Curation, Privacy & Framing Rules

Every single rule below comes from real review feedback across multiple rendered iterations. Enforcing them up front prevents the most common failure modes in AI-edited recap videos.

---

## 1. Strict Privacy & Non-Life Exclusions

Never export or render sensitive, utilitarian, or non-story assets:
- **SQL filter baseline**: `ZTRASHEDSTATE = 0 AND ZHIDDEN = 0 AND ZKINDSUBTYPE NOT IN (10, 103)` (drops Screenshots `10` and Screen Recordings `103`).
- **Visual contact-sheet filter** (must inspect thumbnails before export!):
  - Reject ID cards, passports, driver's licenses, bank cards, visas, boarding passes, medical forms.
  - Reject 1-inch / 2-inch passport/studio ID headshots on solid white/blue/red backdrops.
  - Reject chat logs, order receipts, fitness/finance app captures, text memes, whiteboard slides, blurry pocket floor shots.

---

## 2. Protagonist Discipline & Social Hierarchy

The protagonist is the Photos library owner—even in a multi-person friend group:
1. **Identify the protagonist first** by checking repeated faces in selfies, portrait albums, and mirror shots across the contact sheets. When unsure in a multi-person trip photo, ask or verify via repeated solo appearances before casting anyone in a hero slot.
2. **Never put friends or acquaintances in solo giant-typography hero cutouts** (`CUTOUT_DEPTH`). Those spots (`ARCHIVE`, `NIGHT DRIVE`, `GOLDEN`, etc.) belong exclusively to the protagonist (or their pet / partner if the chapter celebrates them).
3. **Where friends belong**: brief rhythmic flashes (`<= 0.4s`), joyful group photos, 3-up collages, and tilted multi-card `DROP_STACK`s.
4. **Portrait quality filter**: Avoid unflattering super-tight wide-angle face close-ups or awkward mid-blink/candid angles when prettier balanced shots exist in the library.
5. **Same-day / same-outfit separation**: Even without reusing the same file, placing two photos from the same afternoon/outfit back-to-back (e.g., at `00:13` and `00:15`) feels repetitive. Pair different outfits, locations, and color temperatures on adjacent cuts.

---

## 3. Zero-Repeat Enforcement

Libraries contain thousands of photos—there is zero excuse for repeating any photo:
- Register all planned photo IDs in a structured dictionary before rendering.
- Run `effects_lib.verify_unique_plan(...)` at script startup to **assert 0 duplicates** across the entire timeline.
- Never write `photos[i % len(photos)]` on a fast blitz section if the beat count exceeds `len(photos)`; always provide `>= N` distinct photos for `N` beats.

---

## 4. Accurate Location & Date Labels

Never fabricate or guess city/month overlays from adjacent memories:
- Verify latitude/longitude bounds (`ZLATITUDE`, `ZLONGITUDE`) and `ZDATECREATED` directly from `Photos.sqlite` before writing a city name on screen.
- When photos from nearby winter/spring trips share a visual section, prefer **seasonal labels** (`WINTER 2026`, `SPRING 2026`) unless every frame in that sequence strictly belongs to that exact month.

---

## 5. The 4 Framing & Cropping Laws

1. **Orientation Matching**:
   - Vertical slots (`FILMSTRIP_3UP` `454×700`, `TWIN_PIP` `336×448`) take **only portrait images (`h >= w`)** by default, or must be visually verified if square/landscape.
   - Programmatically assert `h >= w` on all `FILMSTRIP_3UP` photos before rendering.
   - Use landscape (`w > h`) photos for full-bleed `1440×1080` backgrounds, `DOUBLE_EXP`, or natural-aspect rotated `DROP_STACK` cards.
2. **Zero Double-Cropping**:
   - Always pass raw file paths to `render_filmstrip_3up` and `render_twin_pip` so `load_photo` crops ONCE from native resolution straight to the panel size (`454×700` or `336×448`). Cropping a portrait to `1440×1080` first and then back to `454×700` slices off faces and arms!
3. **Mandatory `y_bias` Guide-Sheet Audit for Vertical Videos**:
   - Almost all iPhone videos are vertical (`9:16`), which means cropping to `4:3` discards `~43%` of vertical height!
   - A naive top-biased crop (`y_bias = 0.35`) cuts off performers on a stage, cars on a bridge, and pets running in the lower half.
   - Before rendering, inspect `vids_guide.jpg` (showing full uncropped portrait frames overlaid with `25%`, `50%`, `75%` horizontal lines) and assign a custom `y_bias` per video:
     - Pet / ground performer near bottom edge: `y_bias = 0.72 .. 0.92`
     - Person driving / skyline + lower bridge deck: `y_bias = 0.80 .. 0.90`
     - Head/portrait centered with background: `y_bias = 0.36 .. 0.55`
   - When using `TWIN_PIP` over a video, verify the backdrop subject sits horizontally between `x = 460..980` (`y_bias` keeps vertical eye-level aligned between the twin cards).
4. **Uncropped 3:4 Halo Rescue**:
   - If a key vertical shot (like a pet running toward the camera under sunset trees with top sky typography `FIN`) puts the subject in the bottom third and sky in the top half, NO 4:3 crop can hold both. Use `render_uncropped_34_halo` to present the complete `810×1080` 3:4 frame centered over a blurred, darkened halo of itself—preserving 100% of both subject and sky.
