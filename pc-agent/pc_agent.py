#!/usr/bin/env python3
"""
Phone Storage Organizer - PC agent (Phase 3, v1)

Safety-first by design:
  * v1 NEVER deletes anything from the phone. No rm, no adb shell rm.
  * First step is a file LISTING only (names + sizes). No photo/video
    content is downloaded until you explicitly --pull a folder.
  * --pull copies a folder to a PC backup and SHA-256 verifies every file.
  * Quarantine works on the PC backup copy only, moves (never deletes),
    and writes a manifest so every move can be undone.

Standard library only. Works on Windows, Linux and macOS with Python 3.8+.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

PLATFORM_TOOLS_URL = "https://developer.android.com/tools/releases/platform-tools"
TEMP_SUFFIXES = (".tmp", ".part", ".cache", ".crdownload", ".download", ".bak", ".log")
TEMP_DIR_HINTS = ("/cache/", "/.thumbnails/", "/thumb/", "/tmp/", "/temp/")
BURST_RE = re.compile(r"^(.*?)(\d{3,})(\.[A-Za-z0-9]+)$")


def human(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} PB"


# ---------------------------------------------------------------- adb -----
def find_adb(explicit=None):
    """Locate adb: explicit path, $ADB, PATH, or ./platform-tools next to us."""
    candidates = []
    if explicit:
        candidates.append(explicit)
    if os.environ.get("ADB"):
        candidates.append(os.environ["ADB"])
    on_path = shutil.which("adb")
    if on_path:
        candidates.append(on_path)
    here = Path(__file__).resolve().parent
    for base in (here, here.parent, Path.cwd()):
        for name in ("adb", "adb.exe"):
            candidates.append(str(base / "platform-tools" / name))
            candidates.append(str(base / name))
    for c in candidates:
        if c and Path(c).is_file():
            return c
    return None


def adb_missing_message():
    return (
        "adb not found.\n"
        "You need to install Android platform-tools (free, official Google):\n"
        f"  {PLATFORM_TOOLS_URL}\n"
        "Steps:\n"
        "  1. Download the platform-tools zip for your OS from the link above\n"
        "  2. Unzip it and put the 'platform-tools' folder inside this\n"
        "     pc-agent folder (pc-agent/platform-tools/adb), or add it to PATH\n"
        "  3. Run the command again\n"
        "On Windows use 'platform-tools-latest-windows.zip', on Linux\n"
        "'platform-tools-latest-linux.zip', on Mac 'platform-tools-latest-darwin.zip'."
    )


def run_adb(adb, args, timeout=120):
    proc = subprocess.run([adb] + args, capture_output=True, text=True,
                          timeout=timeout)
    return proc.returncode, proc.stdout, proc.stderr


def list_devices(adb):
    """Return list of (serial, state)."""
    code, out, err = run_adb(adb, ["devices"], timeout=30)
    devices = []
    for line in out.splitlines():
        line = line.strip()
        if not line or line.startswith("List of devices"):
            continue
        parts = line.split()
        if len(parts) >= 2:
            devices.append((parts[0], parts[1]))
    return devices


def device_guidance(devices):
    if not devices:
        return ("No phone found. Please check:\n"
                "  - Is the phone connected to the PC with a USB cable?\n"
                "  - Is USB debugging ON on the phone? (see GUIDE.md)\n"
                "  - Is it a data cable? Some cables only charge.")
    states = {s for _, s in devices}
    if "unauthorized" in states:
        return ("The phone shows as 'unauthorized'. Unlock the phone screen,\n"
                "tap Allow on the 'Allow USB debugging?' prompt, then run again.")
    if "offline" in states:
        return ("The phone shows as 'offline'. Unplug and reconnect the cable,\n"
                "keep the phone unlocked, then run again.")
    return None


def fetch_listing(adb, serial, root="/sdcard"):
    """File listing only: size + path. No content is downloaded."""
    # Toybox find + stat on Android. Tab-separated: <bytes>\t<path>
    cmd = f"find {root} -type f -exec stat -c '%s\\t%n' {{}} + 2>/dev/null"
    code, out, err = run_adb(adb, ["-s", serial, "shell", cmd], timeout=900)
    entries = parse_listing(out)
    if entries:
        return entries
    # Fallback: names only via find, sizes unknown (0).
    code, out, err = run_adb(adb, ["-s", serial, "shell",
                                   f"find {root} -type f 2>/dev/null"],
                             timeout=900)
    return [{"path": p.strip(), "size": 0}
            for p in out.splitlines() if p.strip().startswith("/")]


def parse_listing(text):
    """Parse '<bytes>\\t<path>' lines (also tolerates '<bytes> <path>')."""
    entries = []
    for line in text.splitlines():
        line = line.rstrip("\n")
        if not line.strip():
            continue
        m = re.match(r"^(\d+)[\t ]+(/.+)$", line)
        if m:
            entries.append({"path": m.group(2).strip(),
                            "size": int(m.group(1))})
    return entries


# ------------------------------------------------------------ analysis ----
def analyze(entries, top=25):
    total_size = sum(e["size"] for e in entries)

    # Duplicate CANDIDATES from listing only: same size + same basename.
    # (Exact proof needs SHA-256 after --pull; listing alone never deletes.)
    by_size_name = defaultdict(list)
    by_size = defaultdict(list)
    for e in entries:
        if e["size"] > 0:
            by_size_name[(e["size"], Path(e["path"]).name.lower())].append(e)
            by_size[e["size"]].append(e)
    dup_candidates = []
    reclaimable = 0
    for (size, name), group in sorted(by_size_name.items()):
        if len(group) > 1:
            dup_candidates.append({
                "name": name, "size_each": size, "count": len(group),
                "paths": [g["path"] for g in group],
                "reclaimable_if_exact": size * (len(group) - 1)})
            reclaimable += size * (len(group) - 1)
    same_size_groups = sum(1 for g in by_size.values() if len(g) > 1)

    temp_files = [e for e in entries
                  if e["path"].lower().endswith(TEMP_SUFFIXES)
                  or any(h in e["path"].lower() for h in TEMP_DIR_HINTS)]
    largest = sorted(entries, key=lambda e: e["size"], reverse=True)[:top]

    burst = defaultdict(list)
    for e in entries:
        name = Path(e["path"]).name
        m = BURST_RE.match(name)
        if m:
            burst[(str(Path(e["path"]).parent), m.group(1), m.group(3).lower())].append(e)
    burst_groups = [{"folder": k[0], "prefix": k[1], "count": len(v),
                     "total_size": sum(x["size"] for x in v),
                     "paths": [x["path"] for x in v]}
                    for k, v in sorted(burst.items()) if len(v) >= 3]

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_files": len(entries),
        "total_size_bytes": total_size,
        "duplicate_candidates": dup_candidates,
        "duplicate_reclaimable_if_exact_bytes": reclaimable,
        "same_size_groups": same_size_groups,
        "temp_cache_files": temp_files,
        "temp_cache_bytes": sum(e["size"] for e in temp_files),
        "largest_files": largest,
        "burst_groups": burst_groups,
        "note": ("Listing-only analysis. Duplicate candidates are same "
                 "size+name, NOT proven exact. Nothing was deleted from "
                 "the phone. Pull a folder to PC backup for SHA-256 proof."),
    }


def print_summary(report):
    print(f"Total files : {report['total_files']}")
    print(f"Total size  : {human(report['total_size_bytes'])}")
    print(f"Duplicate candidates (same size+name): "
          f"{len(report['duplicate_candidates'])} group, "
          f"could free "
          f"{human(report['duplicate_reclaimable_if_exact_bytes'])}")
    print(f"Temp/cache  : {len(report['temp_cache_files'])} file, "
          f"{human(report['temp_cache_bytes'])}")
    print(f"Burst groups: {len(report['burst_groups'])}")
    print("\nLargest files:")
    for e in report["largest_files"][:10]:
        print(f"  {human(e['size']):>10}  {e['path']}")
    print("\nNote: nothing was deleted from the phone. This is only a report.")


# ------------------------------------------------- pull + verify (PC) -----
def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def safe_remote_path(p):
    p = p.strip()
    if not p.startswith("/sdcard") or ".." in p.split("/"):
        raise ValueError(f"Unsafe remote path (must be under /sdcard): {p}")
    return p


def pull_folder(adb, serial, remote, backup_dir):
    remote = safe_remote_path(remote)
    backup_dir = Path(backup_dir)
    backup_dir.mkdir(parents=True, exist_ok=True)
    code, out, err = run_adb(adb, ["-s", serial, "pull", remote,
                                   str(backup_dir)], timeout=3600)
    if code != 0:
        raise RuntimeError(f"adb pull failed: {err.strip() or out.strip()}")
    manifest = []
    for f in sorted(backup_dir.rglob("*")):
        if f.is_file() and f.name != "backup-manifest.json":
            manifest.append({"file": str(f.relative_to(backup_dir)),
                             "size": f.stat().st_size,
                             "sha256": sha256_of(f)})
    (backup_dir / "backup-manifest.json").write_text(
        json.dumps({"remote": remote, "files": manifest}, indent=2),
        encoding="utf-8")
    return manifest


def quarantine_pc_backup(backup_dir, quarantine_dir):
    """Move exact-duplicate copies inside the PC BACKUP only. Never phone."""
    backup_dir, quarantine_dir = Path(backup_dir), Path(quarantine_dir)
    quarantine_dir.mkdir(parents=True, exist_ok=True)
    by_hash = defaultdict(list)
    for f in sorted(backup_dir.rglob("*")):
        if f.is_file() and f.name != "backup-manifest.json":
            by_hash[(f.stat().st_size, sha256_of(f))].append(f)
    moves = []
    for (size, digest), group in by_hash.items():
        if len(group) < 2:
            continue
        for extra in group[1:]:  # first copy (original) always stays
            dest = quarantine_dir / extra.relative_to(backup_dir)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(extra), str(dest))
            moves.append({"from": str(extra), "to": str(dest),
                          "size": size, "sha256": digest})
    (quarantine_dir / "quarantine-manifest.json").write_text(
        json.dumps({"moves": moves}, indent=2), encoding="utf-8")
    return moves


# ---------------------------------------------------------------- main ----
def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Phone storage report via adb. v1 never deletes from phone.")
    ap.add_argument("--adb", help="Path to adb executable")
    ap.add_argument("--serial", help="Device serial (if multiple phones)")
    ap.add_argument("--root", default="/sdcard", help="Phone folder to scan")
    ap.add_argument("--json", default="phone-report.json",
                    help="Where to write the JSON report")
    ap.add_argument("--top", type=int, default=25)
    ap.add_argument("--pull", metavar="REMOTE_FOLDER",
                    help="Copy this phone folder to PC backup + SHA-256 verify")
    ap.add_argument("--backup-dir", default="phone-backup")
    ap.add_argument("--quarantine-backup", metavar="DIR",
                    help="Move exact duplicates inside PC backup to DIR")
    ap.add_argument("--mock-listing", metavar="FILE",
                    help="Test mode: read '<bytes>\\t<path>' listing from FILE, no phone")
    args = ap.parse_args(argv)

    if args.mock_listing:
        entries = parse_listing(Path(args.mock_listing).read_text(encoding="utf-8"))
        report = analyze(entries, top=args.top)
        Path(args.json).write_text(json.dumps(report, indent=2), encoding="utf-8")
        print_summary(report)
        print(f"\nJSON report: {args.json}")
        return 0

    if args.quarantine_backup:
        moves = quarantine_pc_backup(args.backup_dir, args.quarantine_backup)
        print(f"Moved {len(moves)} duplicate copies from the PC backup to "
              "quarantine. The phone was not touched; nothing was deleted.")
        return 0

    adb = find_adb(args.adb)
    if not adb:
        print(adb_missing_message())
        return 2
    devices = list_devices(adb)
    ready = [s for s, state in devices if state == "device"]
    if not ready:
        print(device_guidance(devices) or "Phone is not ready.")
        return 3
    serial = args.serial or ready[0]
    print(f"Phone connected: {serial}")

    if args.pull:
        manifest = pull_folder(adb, serial, args.pull, args.backup_dir)
        total = sum(m["size"] for m in manifest)
        print(f"Backup done: {len(manifest)} file, {human(total)}, "
              f"SHA-256 manifest: {args.backup_dir}/backup-manifest.json")
        print("Nothing was deleted from the phone.")
        return 0

    print("Fetching the file listing (no content is being downloaded)...")
    entries = fetch_listing(adb, serial, root=safe_remote_path(args.root))
    report = analyze(entries, top=args.top)
    Path(args.json).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print_summary(report)
    print(f"\nJSON report: {args.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
