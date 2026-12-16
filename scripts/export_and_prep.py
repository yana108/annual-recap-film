#!/usr/bin/env python3
"""
Export curated assets from Photos.app by Z_PK, decode HEIC safely via sips,
normalize HDR/portrait videos cleanly to 30fps SDR MP4s, generate uncropped
25%/50%/75% framing audit sheets, and write media_manifest.json.

selected.json format:
{
  "photos": [1234, 5678],
  "videos": [9012, 3456],
  "trims": {"9012": [1.5, 4.5]}
}

Usage:
  python3 export_and_prep.py --selected selected.json --sheets-dir ./work/sheets \
      --out ./work [--lib "~/Pictures/Photos Library.photoslibrary"] [--ffmpeg ffmpeg]
"""
import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import tempfile
import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageOps
from pathlib import Path


def lookup_assets(db_path: Path, pks: list):
    if not pks:
        return {}
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    marks = ",".join("?" for _ in pks)
    rows = con.execute(f"""
        SELECT Z_PK, ZUUID, ZKIND, ZDURATION,
               strftime('%Y-%m-%d %H:%M', datetime(ZDATECREATED + 978307200, 'unixepoch', 'localtime')),
               ZLATITUDE, ZLONGITUDE
        FROM ZASSET WHERE Z_PK IN ({marks})
    """, pks).fetchall()
    return {
        r[0]: {"pk": r[0], "uuid": r[1], "kind": r[2], "dur": r[3], "dt": r[4], "lat": r[5], "lon": r[6]}
        for r in rows
    }


def export_batch(items, exp_dir: Path, timeout_sec: int = 600):
    if not items:
        return
    tmp_dir = Path(tempfile.mkdtemp(prefix="recap_exp_"))
    try:
        lines = [
            f'set destFolder to POSIX file "{tmp_dir}"',
            'tell application "Photos"',
            f'  with timeout of {timeout_sec} seconds',
        ]
        for it in items:
            uid, pk = it["uuid"], it["pk"]
            lines += [
                '    try',
                f'      set mList to (every media item whose id starts with "{uid}")',
                '      if (count of mList) > 0 then',
                f'        set subDir to (POSIX path of destFolder) & "/pk{pk}"',
                '        do shell script "mkdir -p " & quoted form of subDir',
                '        export mList to (POSIX file subDir)',
                '      end if',
                '    end try',
            ]
        lines += ['  end timeout', 'end tell']
        subprocess.run(["osascript", "-e", "\n".join(lines)], check=False, timeout=timeout_sec + 30)

        for it in items:
            pk = it["pk"]
            sub = tmp_dir / f"pk{pk}"
            if not sub.exists():
                continue
            for f in sorted(sub.iterdir()):
                if not f.is_file() or f.stat().st_size < 10000:
                    continue
                ext = f.suffix.lower()
                if it["kind"] == 1 and ext in (".mov", ".mp4", ".m4v"):
                    shutil.move(str(f), str(exp_dir / f"pk{pk}_{it['uuid']}{ext}"))
                elif it["kind"] == 0:
                    if ext in (".heic", ".jpg", ".jpeg", ".png"):
                        shutil.move(str(f), str(exp_dir / f"pk{pk}_{it['uuid']}{ext}"))
                    elif ext == ".mov":
                        shutil.move(str(f), str(exp_dir / f"pk{pk}_{it['uuid']}_live.mov"))
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def make_video_guide_sheet(video_entries, out_img: Path):
    """Draw 25%/50%/75% horizontal guide lines on uncropped video frames for y_bias calibration."""
    if not video_entries:
        return
    cols, cw, ch = 5, 220, 360
    rows_n = (len(video_entries) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * cw, rows_n * ch), (18, 18, 18))
    dr = ImageDraw.Draw(canvas)
    for i, entry in enumerate(video_entries):
        cap = cv2.VideoCapture(entry["path"])
        n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, n // 2))
        ok, fr = cap.read()
        cap.release()
        r, c = divmod(i, cols)
        x0, y0 = c * cw, r * ch
        if ok:
            im = Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
            im.thumbnail((cw - 10, ch - 30), Image.Resampling.LANCZOS)
            px, py = x0 + (cw - im.width) // 2, y0 + 4
            canvas.paste(im, (px, py))
            for frac, col in [(0.25, (80, 200, 255)), (0.50, (255, 220, 80)), (0.75, (255, 90, 90))]:
                ly = py + int(im.height * frac)
                dr.line([(px, ly), (px + im.width, ly)], fill=col, width=1)
        dr.text((x0 + 8, y0 + ch - 22), entry["id"], fill=(240, 225, 180))
    canvas.save(out_img, quality=88)
    print(f"Saved framing guide sheet: {out_img}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selected", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--lib", default="~/Pictures/Photos Library.photoslibrary")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--max-dim", type=int, default=1440)
    args = ap.parse_args()

    sel = json.loads(Path(args.selected).read_text())
    photo_pks = sel.get("photos", [])
    video_pks = sel.get("videos", [])
    trims = sel.get("trims", {})

    lib = Path(os.path.expanduser(args.lib))
    db = lib / "database" / "Photos.sqlite"
    meta_map = lookup_assets(db, photo_pks + video_pks)

    out_base = Path(args.out)
    exp_dir = out_base / "exports"
    png_dir = out_base / "prep_png"
    norm_dir = out_base / "norm_clips"
    verify_dir = out_base / "verify"
    for d in (exp_dir, png_dir, norm_dir, verify_dir):
        d.mkdir(parents=True, exist_ok=True)

    def has_export(pk):
        return any(p.stat().st_size > 10000 for p in exp_dir.glob(f"pk{pk}_*"))

    todo_p = [meta_map[pk] for pk in photo_pks if pk in meta_map and not has_export(pk)]
    todo_v = [meta_map[pk] for pk in video_pks if pk in meta_map and not has_export(pk)]

    for i in range(0, len(todo_p), 8):
        export_batch(todo_p[i:i + 8], exp_dir, timeout_sec=300)
    for i in range(0, len(todo_v), 3):
        export_batch(todo_v[i:i + 3], exp_dir, timeout_sec=600)

    photos_ok, videos_ok = [], []
    for p in sorted(exp_dir.iterdir()):
        if not p.is_file() or p.stat().st_size < 10000 or not p.name.startswith("pk"):
            continue
        pk_str = p.name.split("_")[0][2:]
        if not pk_str.isdigit():
            continue
        pk = int(pk_str)
        m = meta_map.get(pk, {"dt": "", "lat": None, "lon": None})
        ext = p.suffix.lower()

        if ext in (".heic", ".jpg", ".jpeg", ".png") and "_live" not in p.name:
            out_png = png_dir / f"pk_{pk}.png"
            if not out_png.exists() or out_png.stat().st_size < 10000:
                if ext == ".heic":
                    subprocess.check_call(["sips", "-s", "format", "png", str(p), "--out", str(out_png)],
                                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                else:
                    ImageOps.exif_transpose(Image.open(p)).convert("RGB").save(out_png)
            im_chk = ImageOps.exif_transpose(Image.open(out_png)).convert("RGB")
            w, h = im_chk.size
            assert min(w, h) >= 900, f"Low-res decoded PNG {out_png}: {w}x{h}"
            assert float(np.asarray(im_chk).mean()) > 5.0, f"Black/corrupt PNG {out_png}"
            photos_ok.append({
                "id": f"pk_{pk}", "pk": pk, "path": str(out_png),
                "dt": m["dt"], "lat": m["lat"], "lon": m["lon"], "w": w, "h": h,
            })
        elif ext in (".mov", ".mp4", ".m4v") and "_live" not in p.name:
            out_mp4 = norm_dir / f"vid_{pk}.mp4"
            if not out_mp4.exists() or out_mp4.stat().st_size < 10000:
                pr = subprocess.run([args.ffmpeg, "-i", str(p)], capture_output=True, text=True)
                is_hdr = ("arib-std-b67" in pr.stderr) or ("smpte2084" in pr.stderr)
                ts, dur = trims.get(str(pk), [0.5, 4.5])
                vf = [
                    "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p"
                    if is_hdr else "format=yuv420p",
                    f"scale='if(gte(iw,ih),min({args.max_dim},iw),-2)':'if(gte(iw,ih),-2,min({args.max_dim},ih))':flags=lanczos",
                ]
                subprocess.check_call([
                    args.ffmpeg, "-y", "-v", "error", "-ss", f"{float(ts):.2f}", "-i", str(p), "-t", f"{float(dur):.2f}",
                    "-vf", ",".join(vf), "-r", "30", "-an",
                    "-c:v", "libx264", "-crf", "18", "-preset", "fast", str(out_mp4),
                ])
            videos_ok.append({
                "id": f"vid_{pk}", "pk": pk, "path": str(out_mp4),
                "dt": m["dt"], "lat": m["lat"], "lon": m["lon"],
            })

    manifest = {"photos": photos_ok, "videos": videos_ok}
    (out_base / "media_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2))
    make_video_guide_sheet(videos_ok, verify_dir / "vids_guide.jpg")
    print(f"Prepared {len(photos_ok)} photos and {len(videos_ok)} videos -> {out_base / 'media_manifest.json'}")


if __name__ == "__main__":
    main()
