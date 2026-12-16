#!/usr/bin/env python3
"""
Reusable cached multi-layer 16mm / BRTHR compositing engine for annual recap films.
Default canvas: 1440x1080 (4:3 16mm cinema), 30fps.
"""
import subprocess
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter

W, H = 1440, 1080
FPS = 30

FONT_CHALK = "/System/Library/Fonts/Supplemental/Chalkduster.ttf"
FONT_SERIF = "/System/Library/Fonts/Supplemental/Didot.ttc"
FONT_MONO = "/System/Library/Fonts/Supplemental/Courier New Bold.ttf"
FONT_COND = "/System/Library/Fonts/Supplemental/DIN Condensed Bold.ttf"

_IMG_CACHE = {}
_VID_FRAMES_CACHE = {}
_CARD_CACHE = {}
_STICKER_CACHE = {}
_STAR_KERNELS = None
_BARREL_MAP = None
_PRISM_MASK = None
_VIGNETTE_MAP = None


def get_font(path: str, size: int):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def load_photo(path, target_w=W, target_h=H, mode="cover", y_bias=0.35):
    key = (str(path), target_w, target_h, mode, round(y_bias, 2))
    if key in _IMG_CACHE:
        return _IMG_CACHE[key]
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    iw, ih = im.size
    if mode == "cover":
        scale = max(target_w / iw, target_h / ih)
        nw, nh = int(round(iw * scale)), int(round(ih * scale))
        im = im.resize((nw, nh), Image.Resampling.LANCZOS)
        x0 = (nw - target_w) // 2
        y0 = max(0, int((nh - target_h) * y_bias))
        if y0 + target_h > nh:
            y0 = nh - target_h
        im = im.crop((x0, y0, x0 + target_w, y0 + target_h))
    elif mode == "contain":
        scale = min(target_w / iw, target_h / ih)
        im = im.resize((int(round(iw * scale)), int(round(ih * scale))), Image.Resampling.LANCZOS)
    arr = cv2.cvtColor(np.asarray(im, dtype=np.uint8), cv2.COLOR_RGB2BGR)
    if len(_IMG_CACHE) < 180:
        _IMG_CACHE[key] = arr
    return arr


def load_rgba(path, target_w=W, target_h=H, y_bias=0.35):
    key = ("rgba", str(path), target_w, target_h, round(y_bias, 2))
    if key in _IMG_CACHE:
        return _IMG_CACHE[key]
    im = ImageOps.exif_transpose(Image.open(path)).convert("RGBA")
    if (im.width, im.height) != (target_w, target_h):
        iw, ih = im.size
        scale = max(target_w / iw, target_h / ih)
        nw, nh = int(round(iw * scale)), int(round(ih * scale))
        im = im.resize((nw, nh), Image.Resampling.LANCZOS)
        x0 = (nw - target_w) // 2
        y0 = max(0, int((nh - target_h) * y_bias))
        if y0 + target_h > nh:
            y0 = nh - target_h
        im = im.crop((x0, y0, x0 + target_w, y0 + target_h))
    arr = np.asarray(im, dtype=np.uint8)
    _IMG_CACHE[key] = arr
    return arr


def load_video_frames(path, target_w=W, target_h=H, y_bias=0.38):
    key = (str(path), target_w, target_h, round(y_bias, 2))
    if key in _VID_FRAMES_CACHE:
        return _VID_FRAMES_CACHE[key]
    cap = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        fh, fw = fr.shape[:2]
        scale = max(target_w / fw, target_h / fh)
        nw, nh = int(round(fw * scale)), int(round(fh * scale))
        rs = cv2.resize(fr, (nw, nh), interpolation=cv2.INTER_AREA)
        x0 = (nw - target_w) // 2
        y0 = max(0, int((nh - target_h) * y_bias))
        if y0 + target_h > nh:
            y0 = nh - target_h
        frames.append(rs[y0:y0 + target_h, x0:x0 + target_w])
    cap.release()
    if not frames:
        frames = [np.zeros((target_h, target_w, 3), dtype=np.uint8)]
    if len(_VID_FRAMES_CACHE) > 12:
        _VID_FRAMES_CACHE.pop(next(iter(_VID_FRAMES_CACHE)))
    _VID_FRAMES_CACHE[key] = frames
    return frames


def get_vid_frame(path, local_f, speed=1.0, w=W, h=H, clamp=False, y_bias=0.38):
    frs = load_video_frames(path, w, h, y_bias=y_bias)
    idx = int(local_f * speed)
    idx = min(max(0, idx), len(frs) - 1) if clamp else (idx % len(frs))
    return frs[idx]


def get_step_print_frame(path, local_f, y_bias=0.38):
    frs = load_video_frames(path, W, H, y_bias=y_bias)
    n = len(frs)
    out = (
        0.58 * frs[local_f % n].astype(np.float32) +
        0.27 * frs[max(0, local_f - 3) % n].astype(np.float32) +
        0.15 * frs[max(0, local_f - 6) % n].astype(np.float32)
    )
    return np.clip(out, 0, 255).astype(np.uint8)


def get_vignette():
    global _VIGNETTE_MAP
    if _VIGNETTE_MAP is None:
        y, x = np.ogrid[:H, :W]
        r2 = ((x - W / 2.0) / (W / 2.0)) ** 2 + ((y - H / 2.0) / (H / 2.0)) ** 2
        _VIGNETTE_MAP = np.clip(1.0 - 0.28 * np.maximum(0.0, r2 - 0.25), 0.45, 1.0).astype(np.float32)[..., None]
    return _VIGNETTE_MAP


def apply_grade(bgr, mode="CLEAN_FILM", frame_idx=0, vignette=True):
    f = bgr.astype(np.float32)
    if mode in ("GOLDEN_COAST", "NEON_CARWASH"):
        luma = (0.114 * f[..., 0] + 0.587 * f[..., 1] + 0.299 * f[..., 2]) / 255.0
        th = 0.45 if mode == "GOLDEN_COAST" else 0.42
        hi = np.clip((luma - th) * 1.85, 0.0, 1.0)
        lo = np.clip(((th + 0.10) - luma) * 1.85, 0.0, 1.0)
        if mode == "GOLDEN_COAST":
            f[..., 0] += lo * 22.0 - hi * 14.0
            f[..., 1] += lo * 10.0 + hi * 8.0
            f[..., 2] += -lo * 6.0 + hi * 22.0
            f = (f - 128.0) * 1.12 + 130.0
        else:
            f[..., 0] += lo * 28.0 - hi * 18.0
            f[..., 1] += -lo * 4.0 + hi * 6.0
            f[..., 2] += -lo * 10.0 + hi * 28.0
            f = (f - 128.0) * 1.18 + 124.0
    elif mode == "BW_16MM":
        g = (0.114 * f[..., 0] + 0.587 * f[..., 1] + 0.299 * f[..., 2] - 122.0) * 1.38 + 122.0
        f = np.stack([g * 1.01, g, g * 0.98], axis=-1)
    else:
        f = (f - 128.0) * 1.07 + 129.0

    if vignette:
        f *= get_vignette()
    rng = np.random.default_rng(frame_idx * 7919 + 13)
    amp = 7.5 if mode == "BW_16MM" else 4.2
    grain = cv2.resize(rng.normal(0.0, amp, (H // 2, W // 2, 1)).astype(np.float32), (W, H), interpolation=cv2.INTER_NEAREST)[..., None]
    return np.clip(f + grain, 0, 255).astype(np.uint8)


def add_starburst(bgr, strength=0.60, thresh=218):
    global _STAR_KERNELS
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    peaks = np.where(gray > thresh, (gray - thresh).astype(np.float32) / (255 - thresh + 1e-5), 0.0)
    if np.max(peaks) < 0.05:
        return bgr
    sm = cv2.resize(peaks, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    if _STAR_KERNELS is None:
        klen = 51
        k1 = np.zeros((klen, klen), dtype=np.float32)
        k2 = np.zeros((klen, klen), dtype=np.float32)
        c = klen // 2
        for t in range(-c, c + 1):
            w = max(0.0, 1.0 - abs(t) / (c + 1.0)) ** 1.8
            x1, y1, y2 = int(round(c + t * 0.82)), int(round(c + t * 0.57)), int(round(c - t * 0.57))
            if 0 <= x1 < klen and 0 <= y1 < klen:
                k1[y1, x1] = w
            if 0 <= x1 < klen and 0 <= y2 < klen:
                k2[y2, x1] = w
        _STAR_KERNELS = (k1 * 0.16, k2 * 0.16)
    s1 = cv2.filter2D(sm, -1, _STAR_KERNELS[0])
    s2 = cv2.filter2D(sm, -1, _STAR_KERNELS[1])
    halo = cv2.GaussianBlur(sm, (21, 21), 6.0) * 0.45
    flare = cv2.resize(np.clip(s1 + s2 + halo, 0.0, 1.5), (W, H), interpolation=cv2.INTER_LINEAR)
    tint = np.stack([flare * 160.0, flare * 215.0, flare * 255.0], axis=-1) * strength
    return np.clip(bgr.astype(np.float32) + tint, 0, 255).astype(np.uint8)


def apply_prism_grid(bgr, frame_idx, intensity=0.48):
    global _PRISM_MASK
    if _PRISM_MASK is None:
        yy, xx = np.mgrid[0:H, 0:W]
        tile = 26
        edge = np.maximum(np.abs((xx % tile) - tile / 2.0) / (tile / 2.0), np.abs((yy % tile) - tile / 2.0) / (tile / 2.0))
        _PRISM_MASK = (np.clip((edge - 0.82) * 5.5, 0.0, 1.0).astype(np.float32), (((xx // tile) * 73856093 ^ (yy // tile) * 19349663) & 255).astype(np.float32))
    grid_lines, cell_hash = _PRISM_MASK
    shimmer = 0.5 + 0.5 * np.sin(cell_hash * 0.08 + frame_idx * 0.35)
    luma = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255.0
    spark = (grid_lines * (0.45 + 0.55 * shimmer) * (0.35 + 0.9 * luma))[..., None]
    return np.clip(bgr.astype(np.float32) + spark * (220.0 * intensity), 0, 255).astype(np.uint8)


def apply_double_exposure(bg_bgr, fg_bgr, fg_weight=0.58):
    a = bg_bgr.astype(np.float32) / 255.0
    b = fg_bgr.astype(np.float32) / 255.0 * fg_weight
    screened = 1.0 - (1.0 - a) * (1.0 - b)
    return np.clip((0.68 * screened + 0.32 * (0.55 * a + 0.45 * b)) * 255.0, 0, 255).astype(np.uint8)


def apply_peep_lens(bgr):
    global _BARREL_MAP
    if _BARREL_MAP is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        cx, cy, rad = W / 2.0, H / 2.0, min(W, H) * 0.48
        dx, dy = (xx - cx) / rad, (yy - cy) / rad
        r = np.sqrt(dx * dx + dy * dy)
        factor = 1.0 + 0.42 * (r * r)
        _BARREL_MAP = ((cx + dx * factor * rad).astype(np.float32), (cy + dy * factor * rad).astype(np.float32), np.clip((1.02 - r) * 28.0, 0.0, 1.0)[..., None].astype(np.float32))
    mx, my, mask = _BARREL_MAP
    return (cv2.remap(bgr, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT).astype(np.float32) * mask).astype(np.uint8)


def render_sprocket_flash(prev_bgr, next_bgr, prog):
    flash = np.full((H, W, 3), (242, 248, 255), dtype=np.float32)
    base = (0.4 * prev_bgr + 0.6 * flash) if prog < 0.25 else ((0.55 * next_bgr + 0.45 * flash) if prog > 0.78 else flash)
    wx, wy, ww, wh = 62, 416, 178, 248
    crop_next = cv2.resize(next_bgr, (ww, wh), interpolation=cv2.INTER_AREA)
    mask_im = Image.new("L", (ww, wh), 0)
    ImageDraw.Draw(mask_im).rounded_rectangle([0, 0, ww - 1, wh - 1], radius=22, fill=255)
    m = (np.asarray(mask_im.filter(ImageFilter.GaussianBlur(1.5)), dtype=np.float32) / 255.0)[..., None]
    base[wy:wy + wh, wx:wx + ww] = base[wy:wy + wh, wx:wx + ww] * (1.0 - m) + crop_next.astype(np.float32) * m
    return np.clip(base, 0, 255).astype(np.uint8)


def render_solar_flash(bgr, variant=0):
    if variant == 0:
        inv = 255.0 - bgr.astype(np.float32)
        inv[..., 2] = np.clip(inv[..., 2] * 1.15 + 25, 0, 255)
        inv[..., 0] = np.clip(inv[..., 0] * 0.9, 0, 255)
        return inv.astype(np.uint8)
    f = cv2.blur(bgr, (95, 5)).astype(np.float32)
    f[..., 0] *= 0.35
    f[..., 1] = np.clip(f[..., 1] * 1.45 + 65, 0, 255)
    f[..., 2] *= 0.55
    return f.astype(np.uint8)


def render_filmstrip_3up(path_list, frame_idx, grades=("CLEAN_FILM", "CLEAN_FILM", "CLEAN_FILM"), y_biases=(0.35, 0.35, 0.35)):
    canvas = np.full((H, W, 3), (12, 12, 14), dtype=np.uint8)
    pw, ph, gap = 454, 700, 18
    sx0, y0 = (W - (3 * pw + 2 * gap)) // 2, (H - ph) // 2
    for i in range(3):
        x0 = sx0 + i * (pw + gap)
        panel = load_photo(path_list[i % len(path_list)], target_w=pw, target_h=ph, mode="cover", y_bias=y_biases[i % len(y_biases)])
        f = panel.astype(np.float32)
        if grades[i % len(grades)] == "GOLDEN_COAST":
            luma = (0.114 * f[..., 0] + 0.587 * f[..., 1] + 0.299 * f[..., 2]) / 255.0
            hi, lo = np.clip((luma - 0.45) * 1.8, 0.0, 1.0), np.clip((0.55 - luma) * 1.8, 0.0, 1.0)
            f[..., 0] += lo * 18.0 - hi * 12.0
            f[..., 1] += lo * 8.0 + hi * 6.0
            f[..., 2] += -lo * 5.0 + hi * 18.0
            f = (f - 128.0) * 1.10 + 130.0
        else:
            f = (f - 128.0) * 1.07 + 129.0
        canvas[y0:y0 + ph, x0:x0 + pw] = np.clip(f, 0, 255).astype(np.uint8)
        cv2.rectangle(canvas, (x0 - 1, y0 - 1), (x0 + pw, y0 + ph), (48, 44, 38), 2)
    pil = Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB))
    dr = ImageDraw.Draw(pil)
    fm = get_font(FONT_MONO, 18)
    for i in range(3):
        x0 = sx0 + i * (pw + gap)
        dr.text((x0 + 8, y0 - 34), f"KODAK 500T // {24 + i + (frame_idx // 20) % 12}A", fill=(215, 165, 85), font=fm)
        for sx in range(x0 + 18, x0 + pw - 20, 54):
            dr.rounded_rectangle([sx, 58, sx + 22, 82], radius=4, fill=(32, 32, 36))
            dr.rounded_rectangle([sx, H - 82, sx + 22, H - 58], radius=4, fill=(32, 32, 36))
    return cv2.cvtColor(np.asarray(pil), cv2.COLOR_RGB2BGR)


def render_drop_stack(bg_bgr, card_items, visible_n, stickers=None):
    pil = Image.fromarray(cv2.cvtColor((bg_bgr.astype(np.float32) * 0.66).astype(np.uint8), cv2.COLOR_BGR2RGB)).convert("RGBA")
    slots = [(340, 290, -7.5, 450), (730, 320, 6.0, 440), (1060, 480, -4.5, 430), (560, 680, 3.8, 450), (900, 740, -6.2, 420)]
    for i in range(min(visible_n, len(card_items), len(slots))):
        cpath = card_items[i]
        cx, cy, ang, mdim = slots[i]
        ck = (str(cpath), ang, mdim)
        if ck not in _CARD_CACHE:
            cim = ImageOps.exif_transpose(Image.open(cpath)).convert("RGB")
            cim.thumbnail((mdim, mdim), Image.Resampling.LANCZOS)
            bw = 14
            fr_im = Image.new("RGBA", (cim.width + 2 * bw, cim.height + 2 * bw + 14), (244, 240, 232, 255))
            fr_im.paste(cim, (bw, bw))
            rot = fr_im.rotate(ang, resample=Image.Resampling.BICUBIC, expand=True)
            sh = Image.new("RGBA", rot.size, (0, 0, 0, 0))
            sh.paste((0, 0, 0, 255), (0, 0), rot.split()[3].point(lambda p: int(p * 0.55)))
            _CARD_CACHE[ck] = (rot, sh.filter(ImageFilter.GaussianBlur(10)))
        rot, sh = _CARD_CACHE[ck]
        px, py = cx - rot.width // 2, cy - rot.height // 2
        pil.alpha_composite(sh, (px + 10, py + 12))
        pil.alpha_composite(rot, (px, py))
    if stickers and visible_n >= 2:
        sp = stickers[0]
        if (str(sp), 320) not in _STICKER_CACHE:
            sim = Image.open(sp).convert("RGBA")
            sim.thumbnail((320, 320), Image.Resampling.LANCZOS)
            _STICKER_CACHE[(str(sp), 320)] = sim
        sim = _STICKER_CACHE[(str(sp), 320)]
        pil.alpha_composite(sim, (max(0, 175 - sim.width // 2), max(0, 720 - sim.height // 2)))
    return cv2.cvtColor(np.asarray(pil.convert("RGB")), cv2.COLOR_RGB2BGR)


def render_twin_pip(bg_bgr, pip_paths, grades=("CLEAN_FILM", "CLEAN_FILM"), show_n=2):
    out = bg_bgr.copy()
    pw, ph = 336, 448
    rects = [(120, 316, pw, ph), (W - 120 - pw, 316, pw, ph)]
    for i in range(min(show_n, len(pip_paths), 2)):
        x, y, w, h = rects[i]
        crop = load_photo(pip_paths[i], target_w=w, target_h=h, mode="cover")
        if grades[i] == "NEON_CARWASH":
            crop = np.clip((crop.astype(np.float32) - 128.0) * 1.12 + 126.0, 0, 255).astype(np.uint8)
        out[min(H - 1, y + 10):min(H, y + h + 10), min(W - 1, x + 10):min(W, x + w + 10)] = (
            out[min(H - 1, y + 10):min(H, y + h + 10), min(W - 1, x + 10):min(W, x + w + 10)].astype(np.float32) * 0.45
        ).astype(np.uint8)
        out[y:y + h, x:x + w] = crop
        cv2.rectangle(out, (x, y), (x + w, y + h), (235, 245, 250), 3)
    return out


def render_cutout_depth(bg_bgr, cutout_rgba, word, text_color=(242, 206, 120), sublabel=None, y_frac=0.34):
    pil = Image.fromarray(cv2.cvtColor(bg_bgr, cv2.COLOR_BGR2RGB)).convert("RGBA")
    dr = ImageDraw.Draw(pil)
    fsize = 360
    while fsize > 110:
        font = get_font(FONT_COND, fsize)
        bb = dr.textbbox((0, 0), word, font=font)
        if (bb[2] - bb[0]) <= W * 0.88:
            break
        fsize -= 18
    tx = (W - (bb[2] - bb[0])) // 2 - bb[0]
    ty = int(H * y_frac) - (bb[3] - bb[1]) // 2 - bb[1]
    dr.text((tx + 4, ty + 6), word, fill=(10, 10, 14, 150), font=font)
    dr.text((tx, ty), word, fill=(*text_color, 240), font=font)
    pil.alpha_composite(Image.fromarray(cutout_rgba), (0, 0))
    if sublabel:
        ImageDraw.Draw(pil).text((54, H - 62), sublabel, fill=(245, 242, 232, 230), font=get_font(FONT_MONO, 22))
    return cv2.cvtColor(np.asarray(pil.convert("RGB")), cv2.COLOR_RGB2BGR)


def render_uncropped_34_halo(video_path, local_f, speed=0.28, clamp_max=None):
    frs = load_video_frames(video_path, target_w=810, target_h=1080, y_bias=0.5)
    idx = int(local_f * speed)
    if clamp_max is not None:
        idx = min(idx, min(clamp_max, len(frs) - 1))
    else:
        idx = idx % len(frs)
    fg = frs[idx]
    bg = (cv2.GaussianBlur(cv2.resize(fg, (W, H), interpolation=cv2.INTER_AREA), (65, 65), 22).astype(np.float32) * 0.38).astype(np.uint8)
    xp = (W - 810) // 2
    bg[:, xp:xp + 810] = fg
    cv2.rectangle(bg, (xp, 0), (xp + 810, H - 1), (45, 38, 28), 2)
    return bg


def overlay_hand_title(bgr, line1, line2, frame_idx, pos="center", color=(246, 224, 108)):
    pil = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)).convert("RGBA")
    dr = ImageDraw.Draw(pil)
    f1, f2 = get_font(FONT_CHALK, 118 if pos == "center" else 68), get_font(FONT_CHALK, 48 if pos == "center" else 34)
    step = frame_idx // 3
    jx, jy = ((step * 17) % 5) - 2, ((step * 31) % 5) - 2
    b1 = dr.textbbox((0, 0), line1, font=f1)
    x1 = ((W - (b1[2] - b1[0])) // 2 + jx) if pos == "center" else (62 + jx)
    y1 = (int(H * 0.14) + jy) if pos == "center" else (56 + jy)
    dr.text((x1 + 3, y1 + 3), line1, fill=(10, 10, 14, 165), font=f1)
    dr.text((x1, y1), line1, fill=(*color, 245), font=f1)
    if line2:
        b2 = dr.textbbox((0, 0), line2, font=f2)
        x2 = ((W - (b2[2] - b2[0])) // 2 - jx) if pos == "center" else (64 - jx)
        y2 = (int(H * 0.80) - jy) if pos == "center" else (y1 + (b1[3] - b1[1]) + 22)
        dr.text((x2 + 2, y2 + 2), line2, fill=(10, 10, 14, 175), font=f2)
        dr.text((x2, y2), line2, fill=(246, 246, 240, 240), font=f2)
    return cv2.cvtColor(np.asarray(pil.convert("RGB")), cv2.COLOR_RGB2BGR)


def overlay_micro_tag(bgr, text):
    pil = Image.fromarray(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)).convert("RGBA")
    ImageDraw.Draw(pil).text((54, H - 56), text, fill=(240, 236, 224, 215), font=get_font(FONT_MONO, 20))
    return cv2.cvtColor(np.asarray(pil.convert("RGB")), cv2.COLOR_RGB2BGR)


def verify_unique_plan(plan_photos: dict, photos_meta: dict, filmstrip_key_substr="_fs"):
    used = []
    for k, val in plan_photos.items():
        if isinstance(val, str):
            items = [val]
        elif val and isinstance(val[0], tuple):
            items = [x for pair in val for x in pair]
        else:
            items = list(val)
        for pid in items:
            assert pid in photos_meta, f"Missing photo in manifest: {pid} ({k})"
            if filmstrip_key_substr in k:
                pm = photos_meta[pid]
                assert pm["h"] >= pm["w"], f"Filmstrip {k} got landscape photo {pid} ({pm['w']}x{pm['h']})"
            used.append(pid)
    dups = [x for x in set(used) if used.count(x) > 1]
    assert not dups, f"Duplicate photos found across plan: {dups}"
    return len(used)


class ChapterWriter:
    def __init__(self, out_mp4, ffmpeg_bin="ffmpeg", w=W, h=H, fps=FPS):
        self.out_mp4 = str(out_mp4)
        self.proc = subprocess.Popen([
            ffmpeg_bin, "-y", "-v", "error",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps),
            "-i", "pipe:0",
            "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
            self.out_mp4,
        ], stdin=subprocess.PIPE)
        self.frames = 0

    def write(self, bgr):
        self.proc.stdin.write(bgr.tobytes())
        self.frames += 1

    def close(self):
        self.proc.stdin.close()
        if self.proc.wait() != 0:
            raise RuntimeError(f"FFmpeg failed writing {self.out_mp4}")
        print(f"Rendered {Path(self.out_mp4).name}: {self.frames} frames ({self.frames / FPS:.2f}s)")
