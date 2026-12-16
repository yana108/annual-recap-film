#!/usr/bin/env python3
"""
Read-only survey of a macOS Photos library for a target year.
Generates visual contact sheets directly from local derivative JPEGs
without triggering slow iCloud downloads.

Usage:
  python3 survey_photos.py --year 2026 --out ./work/sheets \
      [--lib "~/Pictures/Photos Library.photoslibrary"] [--favorites-only]
"""
import argparse
import datetime
import json
import os
import sqlite3
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

EPOCH = datetime.datetime(2001, 1, 1, tzinfo=datetime.timezone.utc)


def find_thumb(lib: Path, zdir: str, zuuid: str):
    if not zdir or not zuuid:
        return None
    p1 = lib / "resources" / "derivatives" / "masters" / zdir / f"{zuuid}_4_5005_c.jpeg"
    if p1.exists():
        return p1
    alt_dir = lib / "resources" / "derivatives" / zdir
    if alt_dir.exists():
        for fn in alt_dir.iterdir():
            if zuuid in fn.name and fn.suffix.lower() in (".jpeg", ".jpg"):
                return fn
    return None


def make_sheet(items, out_dir: Path, name: str, cols: int = 5):
    if not items:
        print(f"Skipping empty sheet: {name}")
        return
    cw, ch = 320, 260
    rows_n = (len(items) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * cw, rows_n * ch), (18, 18, 18))
    draw = ImageDraw.Draw(canvas)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Courier New Bold.ttf", 13)
    except Exception:
        font = ImageFont.load_default()

    meta_list = []
    for idx, (r, p) in enumerate(items):
        row_i, col_i = divmod(idx, cols)
        x0, y0 = col_i * cw, row_i * ch
        try:
            im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
            im.thumbnail((cw - 12, ch - 34), Image.Resampling.LANCZOS)
            canvas.paste(im, (x0 + (cw - im.width) // 2, y0 + 6))
        except Exception:
            draw.rectangle([x0 + 6, y0 + 6, x0 + cw - 6, y0 + ch - 30], fill=(80, 20, 20))
        tag = f"#{r[0]} {r[4]} {r[5]}"
        draw.rectangle([x0, y0 + ch - 26, x0 + cw, y0 + ch], fill=(10, 10, 10))
        draw.text((x0 + 6, y0 + ch - 22), tag[:38], fill=(240, 230, 190), font=font)
        meta_list.append({
            "pk": r[0], "ts": r[1], "uuid": r[2], "dir": r[3],
            "dt": r[4], "label": r[5], "kind": r[6], "sub": r[7],
            "dur": r[8], "lat": r[9], "lon": r[10], "w": r[11], "h": r[12],
            "fn": r[13], "thumb": str(p),
        })

    out_img = out_dir / f"{name}.jpg"
    canvas.save(out_img, quality=88)
    (out_dir / f"{name}.json").write_text(json.dumps(meta_list, ensure_ascii=False, indent=2))
    print(f"Saved {out_img} ({len(items)} items)")


def detect_album_join(cur):
    """Detect Z_xxASSETS join table and its asset/album columns across macOS Photos schemas."""
    tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'Z_%ASSETS'")]
    for tbl in tables:
        cols = [r[1] for r in cur.execute(f"PRAGMA table_info({tbl})")]
        alb_col = next((c for c in cols if "ALBUM" in c), None)
        ast_col = next((c for c in cols if "ASSET" in c), None)
        if alb_col and ast_col:
            return tbl, alb_col, ast_col
    return None, None, None


def main():
    ap = argparse.ArgumentParser(description="Survey macOS Photos library and build curation contact sheets.")
    ap.add_argument("--year", type=int, required=True)
    ap.add_argument("--out", required=True, help="Output directory for contact sheets and JSONs")
    ap.add_argument("--lib", default="~/Pictures/Photos Library.photoslibrary")
    ap.add_argument("--favorites-only", action="store_true")
    args = ap.parse_args()

    lib = Path(os.path.expanduser(args.lib))
    db = lib / "database" / "Photos.sqlite"
    assert db.exists(), f"Photos.sqlite not found at {db}"

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    t0 = (datetime.datetime(args.year, 1, 1, tzinfo=datetime.timezone.utc) - EPOCH).total_seconds()
    t1 = (datetime.datetime(args.year + 1, 1, 1, tzinfo=datetime.timezone.utc) - EPOCH).total_seconds()
    fav_clause = "AND ZFAVORITE = 1" if args.favorites_only else ""

    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    cur = con.cursor()

    total, vids, favs, lives = cur.execute(f"""
        SELECT COUNT(*),
               SUM(CASE WHEN ZKIND=1 THEN 1 ELSE 0 END),
               SUM(CASE WHEN ZFAVORITE=1 THEN 1 ELSE 0 END),
               SUM(CASE WHEN ZKINDSUBTYPE=2 THEN 1 ELSE 0 END)
        FROM ZASSET
        WHERE ZDATECREATED >= ? AND ZDATECREATED < ?
          AND ZTRASHEDSTATE=0 AND ZHIDDEN=0 AND ZKINDSUBTYPE NOT IN (10, 103)
          {fav_clause}
    """, (t0, t1)).fetchone()
    print(f"Year {args.year}: total={total}, videos={vids}, favorites={favs}, live_photos={lives}")

    # Monthly counts
    print("\n=== BY MONTH ===")
    for row in cur.execute(f"""
        SELECT strftime('%Y-%m', datetime(ZDATECREATED + 978307200, 'unixepoch', 'localtime')) as m,
               COUNT(*), SUM(CASE WHEN ZKIND=1 THEN 1 ELSE 0 END)
        FROM ZASSET
        WHERE ZDATECREATED >= ? AND ZDATECREATED < ?
          AND ZTRASHEDSTATE=0 AND ZHIDDEN=0 AND ZKINDSUBTYPE NOT IN (10, 103) {fav_clause}
        GROUP BY m ORDER BY m
    """, (t0, t1)):
        print(f"  {row[0]}: total={row[1]}, videos={row[2]}")

    # GPS clusters
    print("\n=== TOP GPS CLUSTERS (>= 15 assets) ===")
    clusters = cur.execute(f"""
        SELECT ROUND(ZLATITUDE, 1) as la, ROUND(ZLONGITUDE, 1) as lo, COUNT(*) as cnt,
               MIN(strftime('%m-%d', datetime(ZDATECREATED + 978307200, 'unixepoch', 'localtime'))) as dmin,
               MAX(strftime('%m-%d', datetime(ZDATECREATED + 978307200, 'unixepoch', 'localtime'))) as dmax
        FROM ZASSET
        WHERE ZDATECREATED >= ? AND ZDATECREATED < ?
          AND ZTRASHEDSTATE=0 AND ZHIDDEN=0 AND ZKINDSUBTYPE NOT IN (10, 103)
          AND ZLATITUDE > -90 {fav_clause}
        GROUP BY la, lo HAVING cnt >= 15
        ORDER BY cnt DESC LIMIT 20
    """, (t0, t1)).fetchall()
    for c in clusters:
        print(f"  ({c[0]}, {c[1]}): {c[2]} items ({c[3]}..{c[4]})")

    # Home coordinate guess = largest GPS cluster
    home = (clusters[0][0], clusters[0][1]) if clusters else None
    seen_pks = set()

    # Sheet 1: Top Travel Gems outside primary home cluster
    if home:
        s1_rows = cur.execute(f"""
            SELECT Z_PK, ZDATECREATED, ZUUID, ZDIRECTORY,
                   strftime('%m-%d %H:%M', datetime(ZDATECREATED + 978307200, 'unixepoch', 'localtime')),
                   PRINTF('%.1f,%.1f', ZLATITUDE, ZLONGITUDE), ZKIND, ZKINDSUBTYPE, ZDURATION,
                   ZLATITUDE, ZLONGITUDE, ZWIDTH, ZHEIGHT, ZFILENAME
            FROM ZASSET
            WHERE ZDATECREATED >= ? AND ZDATECREATED < ?
              AND ZTRASHEDSTATE=0 AND ZHIDDEN=0 AND ZKINDSUBTYPE NOT IN (10, 103)
              AND ZLATITUDE > -90
              AND NOT (ZLATITUDE BETWEEN ? AND ? AND ZLONGITUDE BETWEEN ? AND ?)
              {fav_clause}
            ORDER BY ZOVERALLAESTHETICSCORE DESC, ZCURATIONSCORE DESC
            LIMIT 400
        """, (t0, t1, home[0] - 0.35, home[0] + 0.35, home[1] - 0.45, home[1] + 0.45)).fetchall()
        s1 = []
        for r in s1_rows:
            if any(abs(r[1] - p[0][1]) < 900 for p in s1):
                continue
            th = find_thumb(lib, r[3], r[2])
            if th:
                s1.append((r, th))
                seen_pks.add(r[0])
            if len(s1) >= 40:
                break
        make_sheet(s1, out_dir, "sheet1_travel", cols=5)

    # Sheet 2: Top Custom User Albums (excluding common messenger exports unless desired)
    join_tbl, alb_col, ast_col = detect_album_join(cur)
    if join_tbl:
        print("\n=== TOP CUSTOM ALBUMS ===")
        albs = cur.execute(f"""
            SELECT g.ZTITLE, COUNT(a.Z_PK) as cnt
            FROM ZGENERICALBUM g
            JOIN {join_tbl} j ON j.{alb_col} = g.Z_PK
            JOIN ZASSET a ON a.Z_PK = j.{ast_col}
            WHERE a.ZDATECREATED >= ? AND a.ZDATECREATED < ?
              AND a.ZTRASHEDSTATE=0 AND a.ZHIDDEN=0 AND a.ZKINDSUBTYPE NOT IN (10, 103)
              AND g.ZTITLE IS NOT NULL AND g.ZTITLE != ''
            GROUP BY g.ZTITLE ORDER BY cnt DESC LIMIT 15
        """, (t0, t1)).fetchall()
        for a in albs:
            print(f"  {a[0]}: {a[1]}")

        s2 = []
        for title, _ in albs[:6]:
            rows_a = cur.execute(f"""
                SELECT a.Z_PK, a.ZDATECREATED, a.ZUUID, a.ZDIRECTORY,
                       strftime('%m-%d %H:%M', datetime(a.ZDATECREATED + 978307200, 'unixepoch', 'localtime')),
                       SUBSTR(g.ZTITLE, 1, 10), a.ZKIND, a.ZKINDSUBTYPE, a.ZDURATION,
                       a.ZLATITUDE, a.ZLONGITUDE, a.ZWIDTH, a.ZHEIGHT, a.ZFILENAME
                FROM ZGENERICALBUM g
                JOIN {join_tbl} j ON j.{alb_col} = g.Z_PK
                JOIN ZASSET a ON a.Z_PK = j.{ast_col}
                WHERE g.ZTITLE = ? AND a.ZDATECREATED >= ? AND a.ZDATECREATED < ?
                  AND a.ZTRASHEDSTATE=0 AND a.ZHIDDEN=0 AND a.ZKINDSUBTYPE NOT IN (10, 103)
                  {fav_clause.replace('ZFAVORITE', 'a.ZFAVORITE')}
                ORDER BY a.ZOVERALLAESTHETICSCORE DESC LIMIT 40
            """, (title, t0, t1)).fetchall()
            cnt = 0
            for r in rows_a:
                if r[0] in seen_pks or any(abs(r[1] - p[0][1]) < 600 for p in s2):
                    continue
                th = find_thumb(lib, r[3], r[2])
                if th:
                    s2.append((r, th))
                    seen_pks.add(r[0])
                    cnt += 1
                if cnt >= 7 or len(s2) >= 40:
                    break
        make_sheet(s2, out_dir, "sheet2_albums", cols=5)

    # Sheet 3: Top Videos (2.5s..35s)
    v_rows = cur.execute(f"""
        SELECT Z_PK, ZDATECREATED, ZUUID, ZDIRECTORY,
               strftime('%m-%d %H:%M', datetime(ZDATECREATED + 978307200, 'unixepoch', 'localtime')),
               'VID ' || PRINTF('%.1fs', ZDURATION), ZKIND, ZKINDSUBTYPE, ZDURATION,
               ZLATITUDE, ZLONGITUDE, ZWIDTH, ZHEIGHT, ZFILENAME
        FROM ZASSET
        WHERE ZDATECREATED >= ? AND ZDATECREATED < ?
          AND ZTRASHEDSTATE=0 AND ZHIDDEN=0 AND ZKIND=1 AND ZKINDSUBTYPE != 103
          AND ZDURATION BETWEEN 2.5 AND 35.0 {fav_clause}
        ORDER BY ZOVERALLAESTHETICSCORE DESC, ZCURATIONSCORE DESC
        LIMIT 250
    """, (t0, t1)).fetchall()
    s3 = []
    for r in v_rows:
        if r[0] in seen_pks or any(abs(r[1] - p[0][1]) < 1200 for p in s3):
            continue
        th = find_thumb(lib, r[3], r[2])
        if th:
            s3.append((r, th))
            seen_pks.add(r[0])
        if len(s3) >= 40:
            break
    make_sheet(s3, out_dir, "sheet3_videos", cols=5)

    # Sheet 4: Monthly Top Aesthetic Photos (3 per month across all 12 months)
    s4 = []
    for m in range(1, 13):
        m0 = (datetime.datetime(args.year, m, 1, tzinfo=datetime.timezone.utc) - EPOCH).total_seconds()
        m1_dt = datetime.datetime(args.year, m + 1, 1, tzinfo=datetime.timezone.utc) if m < 12 else datetime.datetime(args.year + 1, 1, 1, tzinfo=datetime.timezone.utc)
        m1 = (m1_dt - EPOCH).total_seconds()
        m_rows = cur.execute(f"""
            SELECT Z_PK, ZDATECREATED, ZUUID, ZDIRECTORY,
                   strftime('%m-%d %H:%M', datetime(ZDATECREATED + 978307200, 'unixepoch', 'localtime')),
                   CASE WHEN ZKINDSUBTYPE=2 THEN 'LIVE' ELSE 'PHOTO' END,
                   ZKIND, ZKINDSUBTYPE, ZDURATION, ZLATITUDE, ZLONGITUDE, ZWIDTH, ZHEIGHT, ZFILENAME
            FROM ZASSET
            WHERE ZDATECREATED >= ? AND ZDATECREATED < ?
              AND ZTRASHEDSTATE=0 AND ZHIDDEN=0 AND ZKIND=0 AND ZKINDSUBTYPE NOT IN (10, 103)
              AND ZWIDTH >= 1000 AND ZHEIGHT >= 1000 {fav_clause}
            ORDER BY ZOVERALLAESTHETICSCORE DESC, ZCURATIONSCORE DESC
            LIMIT 40
        """, (m0, m1)).fetchall()
        cnt = 0
        for r in m_rows:
            if r[0] in seen_pks or any(abs(r[1] - p[0][1]) < 3600 for p in s4):
                continue
            th = find_thumb(lib, r[3], r[2])
            if th:
                s4.append((r, th))
                seen_pks.add(r[0])
                cnt += 1
            if cnt >= 3:
                break
    make_sheet(s4, out_dir, "sheet4_monthly", cols=6)


if __name__ == "__main__":
    main()
