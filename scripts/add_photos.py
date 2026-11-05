#!/usr/bin/env python3
"""Add photos to the Photography page.

Resizes each source photo into images/gallery/<section>/{web,thumb}/, strips
metadata (including GPS), converts to sRGB, and appends an entry to
_data/photography.yml. RAW files (.dng/.arw/.raf/...) are rendered with macOS
`sips` (default RAW rendering, no Lightroom edits).

Usage:
  python3 scripts/add_photos.py manifest.json
  python3 scripts/add_photos.py --section street --alt "Night market" photo.jpg

Manifest: a JSON list of {"src": path, "section": id, "alt": text,
"title": optional section title (used when the section is new)}.
"""
import argparse
import io
import json
import os
import re
import subprocess
import sys
import tempfile

import yaml
from PIL import Image, ImageCms, ImageOps

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(REPO, "_data", "photography.yml")
GALLERY = os.path.join(REPO, "images", "gallery")
WEB_EDGE, THUMB_EDGE = 2048, 720
BANNER_RATIO = 2.4  # a group's first photo wider than this spans the full grid width
RAW_EXT = {".dng", ".arw", ".raf", ".cr2", ".cr3", ".nef", ".orf", ".rw2"}
HEADER = """# Photography page data. Each section renders as a masonry grid in source order.
# file: name inside images/gallery/<section id>/{thumb,web}/ ; w/h: thumb pixel size
# banner: true makes a group's first photo span the full grid width (wide panoramas).
# Add photos with: python3 scripts/add_photos.py (see the script header).
"""


def load_image(src):
    ext = os.path.splitext(src)[1].lower()
    if ext in RAW_EXT:
        with tempfile.TemporaryDirectory() as tmp:
            out = os.path.join(tmp, "raw.jpg")
            subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "best",
                            "-Z", str(WEB_EDGE), src, "--out", out],
                           check=True, capture_output=True)
            im = Image.open(out)
            im.load()
    else:
        im = Image.open(src)
        im.load()
    im = ImageOps.exif_transpose(im)
    icc = im.info.get("icc_profile")
    if icc:
        try:
            srgb = ImageCms.createProfile("sRGB")
            im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(icc)), srgb, outputMode="RGB")
        except Exception:
            pass
    return im.convert("RGB")


def resized(im, edge):
    im = im.copy()
    im.thumbnail((edge, edge), Image.LANCZOS)
    return im


def next_name(section_id, sections):
    nums = [0]
    for s in sections:
        if s["id"] == section_id:
            for p in s["photos"]:
                m = re.search(r"-(\d+)\.jpg$", p["file"])
                if m:
                    nums.append(int(m.group(1)))
    folder = os.path.join(GALLERY, section_id, "web")
    if os.path.isdir(folder):
        for f in os.listdir(folder):
            m = re.search(r"-(\d+)\.jpg$", f)
            if m:
                nums.append(int(m.group(1)))
    return f"{section_id}-{max(nums) + 1:02d}.jpg"


def emit(sections):
    def q(s):
        return '"' + str(s).replace("\\", "\\\\").replace('"', '\\"') + '"'

    lines = [HEADER.rstrip("\n"), "sections:"]
    for s in sections:
        lines += [f"  - id: {s['id']}", f"    title: {s['title']}"]
        if s.get("subtitle"):
            lines.append(f"    subtitle: {q(s['subtitle'])}")
        lines.append("    photos:")
        for p in s["photos"]:
            extra = ", banner: true" if p.get("banner") else ""
            lines.append(f"      - {{ file: {p['file']}, w: {p['w']}, h: {p['h']}, alt: {q(p.get('alt', ''))}{extra} }}")
    return "\n".join(lines) + "\n"


def add(entries):
    data = yaml.safe_load(open(DATA, encoding="utf-8")) or {"sections": []}
    sections = data["sections"]
    for e in entries:
        sid = e["section"]
        sec = next((s for s in sections if s["id"] == sid), None)
        if sec is None:
            sec = {"id": sid, "title": e.get("title") or sid.title(), "photos": []}
            sections.append(sec)
        im = load_image(e["src"])
        name = next_name(sid, sections)
        for kind, edge, quality in (("web", WEB_EDGE, 88), ("thumb", THUMB_EDGE, 82)):
            folder = os.path.join(GALLERY, sid, kind)
            os.makedirs(folder, exist_ok=True)
            out = resized(im, edge)
            out.save(os.path.join(folder, name), "JPEG", quality=quality, optimize=True, progressive=True)
            if kind == "thumb":
                w, h = out.size
        entry = {"file": name, "w": w, "h": h, "alt": e.get("alt", "")}
        if w / h > BANNER_RATIO and not sec["photos"]:
            entry["banner"] = True  # only a group's opening panorama spans the row
        sec["photos"].append(entry)
        print(f"{sid}/{name}  <-  {e['src']}")
    open(DATA, "w", encoding="utf-8").write(emit(sections))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="+", help="manifest.json, or photo files with --section")
    ap.add_argument("--section")
    ap.add_argument("--title")
    ap.add_argument("--alt", default="")
    a = ap.parse_args()
    if len(a.inputs) == 1 and a.inputs[0].endswith(".json"):
        entries = json.load(open(a.inputs[0], encoding="utf-8"))
    else:
        if not a.section:
            sys.exit("--section is required when passing photo files")
        entries = [{"src": p, "section": a.section, "title": a.title, "alt": a.alt} for p in a.inputs]
    add(entries)


if __name__ == "__main__":
    main()
