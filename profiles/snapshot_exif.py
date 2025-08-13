#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Export full metadata from JPEGs to JSON files using ExifTool,
and additionally emit compact, bot-ready EXIF profile JSONs.

Full JSON: <name>.json
Profile JSON: <name>.profile.json

Usage examples:
  python3 snapshot_exif.py --dir profiles/Apple
  python3 snapshot_exif.py --dir profiles/Apple --out profiles/Apple_exif
  python3 snapshot_exif.py --dir profiles/Apple --recurse
"""

import os
import sys
import json
import shutil
import argparse
import subprocess
from pathlib import Path
from typing import List, Dict, Any

# ----- Helpers -----

def resolve_exiftool_path() -> str:
    """Find exiftool via EXIFTOOL_PATH or system PATH (common locations as fallback)."""
    env_path = os.getenv("EXIFTOOL_PATH")
    if env_path and Path(env_path).exists():
        return env_path
    which = shutil.which("exiftool")
    if which:
        return which
    for p in ("/usr/bin/exiftool", "/usr/local/bin/exiftool", "C:\\Program Files\\exiftool\\exiftool.exe"):
        if Path(p).exists():
            return p
    raise FileNotFoundError(
        "exiftool not found. Install it (e.g. Ubuntu: 'sudo apt-get install -y libimage-exiftool-perl') "
        "or set EXIFTOOL_PATH environment variable to the full path."
    )

def find_images(root: Path, recurse: bool) -> List[Path]:
    if recurse:
        files = [p for p in root.rglob("*") if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg"}]
    else:
        files = [p for p in root.iterdir() if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg"}]
    files.sort()
    return files

def exiftool_json(exiftool_bin: str, img: Path) -> Dict[str, Any]:
    """Call exiftool to export as JSON with rich options and return the first record."""
    cmd = [
        exiftool_bin,
        "-j", "-a", "-u", "-G1", "-ee", "-n", "-struct", "-sort",
        str(img)
    ]
    proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ExifTool error for {img}: {proc.stderr.strip()}")

    data = json.loads(proc.stdout)
    if not isinstance(data, list) or not data:
        raise ValueError("Empty JSON from exiftool")
    record = data[0]
    return record

def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)

# Tag selection/normalization for bot profile
PROFILE_KEYS = [
    # Basic identity
    "Make","Model","Software",
    # Exposure set
    "ExposureTime","FNumber","ISOSpeedRatings","ExposureProgram","ExposureBiasValue",
    "ShutterSpeedValue","ApertureValue","BrightnessValue",
    # Metering/flash/scene
    "MeteringMode","Flash","WhiteBalance","SceneCaptureType","ExposureMode","LightSource","CustomRendered",
    # Optics
    "FocalLength","FocalLengthIn35mmFilm","LensMake","LensModel","LensSpecification",
    # Color/space
    "ColorSpace","XResolution","YResolution","ResolutionUnit","YCbCrPositioning",
    # Dates
    "DateTimeOriginal","DateTimeDigitized"
]

# Alias map from ExifTool tags to our bot's expected keys
ALIAS_MAP = {
    "ISO": "ISOSpeedRatings",
    "ExposureCompensation": "ExposureBiasValue",
    "CreateDate": "DateTimeDigitized",
    "DateTime": "DateTimeOriginal",
}

def pick(record: Dict[str, Any], tag: str):
    """Pick value by tag name ignoring group (e.g. finds IFD0:Make, EXIF:ISO, etc.)."""
    if tag in record:
        return record[tag]
    # prefer group-suffixed matches like "EXIF:ISO" or "IFD0:Make"
    for k, v in record.items():
        if isinstance(k, str) and k.endswith(":" + tag):
            return v
    return None

def build_bot_profile(full: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize and reduce full exiftool JSON to a compact profile for the bot."""
    profile: Dict[str, Any] = {}

    # 1) copy known keys (group-agnostic)
    for key in PROFILE_KEYS:
        val = pick(full, key)
        if val is not None:
            profile[key] = val

    # 2) handle aliases (e.g. ISO -> ISOSpeedRatings)
    for src, dst in ALIAS_MAP.items():
        if dst not in profile:
            val = pick(full, src)
            if val is not None:
                profile[dst] = val

    # 3) sanitize types and values
    # ExposureProgram, MeteringMode, Flash, WhiteBalance, SceneCaptureType etc are numeric with -n
    # ExposureTime may be float seconds; bot accepts float (writer will jitter slightly).
    # FocalLength sometimes like "24" or "24 mm" -> keep numeric if possible.
    def to_float(x):
        try:
            return float(str(x).replace("mm","").strip())
        except Exception:
            return x

    if "FocalLength" in profile:
        profile["FocalLength"] = to_float(profile["FocalLength"])

    if "FNumber" in profile:
        try:
            profile["FNumber"] = float(profile["FNumber"])
        except Exception:
            pass

    # Resolution unit should be exactly 'inches' if numeric 2
    if "ResolutionUnit" in profile and str(profile["ResolutionUnit"]).isdigit():
        if int(profile["ResolutionUnit"]) == 2:
            profile["ResolutionUnit"] = "inches"

    # 4) Ensure Orientation is normalized to 1 (our writer sets it anyway, but ok to include)
    profile.setdefault("Orientation", 1)

    # 5) Minimal sensible defaults if absent
    profile.setdefault("ColorSpace", "sRGB")
    profile.setdefault("YCbCrPositioning", 1)  # 1=centered, 2=co-sited (we can keep 2 as well)

    return profile

# ----- Main flow -----

def main():
    parser = argparse.ArgumentParser(description="Export EXIF/XMP/IPTC to JSON and bot profiles using ExifTool")
    parser.add_argument("--dir", type=str, default="profiles/Apple", help="Directory with images")
    parser.add_argument("--out", type=str, default="", help="Output directory (default: alongside images)")
    parser.add_argument("--recurse", action="store_true", help="Recurse into subfolders")
    parser.add_argument("--no-full", action="store_true", help="Do not emit full JSON dumps")
    parser.add_argument("--no-profile", action="store_true", help="Do not emit bot-ready profile JSONs")
    args = parser.parse_args()

    src_dir = Path(args.dir).resolve()
    if not src_dir.exists():
        print(f"❌ Directory not found: {src_dir}", file=sys.stderr)
        sys.exit(1)

    try:
        exiftool_bin = resolve_exiftool_path()
    except FileNotFoundError as e:
        print(f"❌ {e}", file=sys.stderr)
        sys.exit(2)

    images = find_images(src_dir, recurse=args.recurse)
    if not images:
        print("⚠️ No JPG/JPEG files found.")
        sys.exit(0)

    out_dir = Path(args.out).resolve() if args.out else None
    print(f"▶ Found {len(images)} file(s). Using exiftool: {exiftool_bin}")
    for i, img in enumerate(images, 1):
        # Compute output paths
        if out_dir:
            full_json_path = out_dir / (img.stem + ".json")
            profile_json_path = out_dir / (img.stem + ".profile.json")
        else:
            full_json_path = img.with_suffix(".json")
            profile_json_path = img.with_suffix(".profile.json")

        try:
            full = exiftool_json(exiftool_bin, img)
            # Make source path short
            try:
                full["SourceFile"] = img.name
            except Exception:
                pass

            if not args.no_full:
                write_json(full_json_path, full)

            if not args.no_profile:
                profile = build_bot_profile(full)
                write_json(profile_json_path, profile)

            print(f"[{i}/{len(images)}] ✅ {img.name} → "
                  f"{'' if args.no_full else full_json_path.name} "
                  f"{'' if args.no_profile else profile_json_path.name}".strip())

        except Exception as e:
            print(f"[{i}/{len(images)}] ❌ {img.name}: {e}", file=sys.stderr)

if __name__ == "__main__":
    main()
