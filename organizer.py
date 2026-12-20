#!/usr/bin/env python3
"""
Phone Storage Organizer — MVP prototype (stdlib only, no dependencies).

Scans a folder (e.g. an exported phone DCIM/Downloads copy) and reports:
  1. Exact duplicate files (SHA-256) with reclaimable space
  2. Largest files
  3. Temp/cache-like files (extensions + names)
  4. Similar-name / burst-photo groups (IMG_20260101_120001, ...002, ...)

SAFETY: dry-run by default. NEVER deletes anything.
With --quarantine DIR it MOVES duplicate copies (keeping the first/original)
into DIR, preserving relative paths, and writes a manifest so every move
can be undone. Originals are never touched.
"""
import argparse, hashlib, json, os, re, shutil, sys
from collections import defaultdict
from pathlib import Path

TEMP_EXTS = {".tmp", ".temp", ".cache", ".log", ".bak", ".old", ".part",
             ".crdownload", ".download", ".thumb", ".nomedia"}
TEMP_NAME_HINTS = ("cache", "temp", "tmp", "thumbnail", ".thumbnails")
BURST_RE = re.compile(r"^(.*?)(\d{3,})(\.[^.]+)$")  # name + long number + ext


def sha256_of(p: Path, chunk=1 << 20) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def human(n: int) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or unit == "TB":
            return f"{n:.1f} {unit}" if unit != "B" else f"{n} B"
        n /= 1024


def scan(root: Path):
    files = []
    for dirpath, _dirs, names in os.walk(root):
        for name in names:
            p = Path(dirpath) / name
            try:
                size = p.stat().st_size
            except OSError:
                continue
            files.append({"path": p, "rel": str(p.relative_to(root)),
                          "size": size, "name": name})
    return files


def find_duplicates(files):
    by_size = defaultdict(list)
    for f in files:
        if f["size"] > 0:
            by_size[f["size"]].append(f)
    dup_groups = []
    for size, group in by_size.items():
        if len(group) < 2:
            continue
        by_hash = defaultdict(list)
        for f in group:
            by_hash[sha256_of(f["path"])].append(f)
        for digest, same in by_hash.items():
            if len(same) > 1:
                same.sort(key=lambda x: x["rel"])  # first = keep as original
                dup_groups.append({"sha256": digest, "size_each": size,
                                   "files": same,
                                   "reclaimable": size * (len(same) - 1)})
    dup_groups.sort(key=lambda g: -g["reclaimable"])
    return dup_groups


def find_temp(files):
    out = []
    for f in files:
        ext = Path(f["name"]).suffix.lower()
        low = f["rel"].lower()
        if ext in TEMP_EXTS or any(h in low for h in TEMP_NAME_HINTS):
            out.append(f)
    return sorted(out, key=lambda x: -x["size"])


def find_bursts(files):
    groups = defaultdict(list)
    for f in files:
        m = BURST_RE.match(f["name"])
        if m:
            prefix, _num, ext = m.groups()
            groups[(str(f["path"].parent), prefix, ext.lower())].append(f)
    return [sorted(g, key=lambda x: x["name"])
            for g in groups.values() if len(g) >= 3]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("folder", help="Folder to scan (exported phone files)")
    ap.add_argument("--top", type=int, default=15, help="Largest files to list")
    ap.add_argument("--quarantine", metavar="DIR",
                    help="MOVE duplicate copies into DIR (never deletes). "
                         "Without this flag: dry-run report only.")
    ap.add_argument("--json", metavar="FILE", help="Also write JSON report")
    args = ap.parse_args()

    root = Path(args.folder).expanduser().resolve()
    if not root.is_dir():
        sys.exit(f"Folder not found: {root}")

    files = scan(root)
    total = sum(f["size"] for f in files)
    dups = find_duplicates(files)
    temp = find_temp(files)
    bursts = find_bursts(files)
    largest = sorted(files, key=lambda x: -x["size"])[:args.top]

    dup_reclaim = sum(g["reclaimable"] for g in dups)
    temp_total = sum(f["size"] for f in temp)

    print(f"=== Phone Storage Organizer report: {root} ===")
    print(f"Files: {len(files)}   Total size: {human(total)}")
    print(f"\n-- Exact duplicates (SHA-256): {len(dups)} groups, "
          f"reclaimable {human(dup_reclaim)} --")
    for g in dups:
        print(f"  {human(g['size_each'])} x{len(g['files'])}  "
              f"keep: {g['files'][0]['rel']}")
        for f in g["files"][1:]:
            print(f"      duplicate copy: {f['rel']}")
    print(f"\n-- Temp/cache-like: {len(temp)} files, {human(temp_total)} --")
    for f in temp[:20]:
        print(f"  {human(f['size']):>10}  {f['rel']}")
    print(f"\n-- Burst/similar-name groups: {len(bursts)} --")
    for g in bursts:
        print(f"  {len(g)} files, {human(sum(f['size'] for f in g))}: "
              f"{g[0]['name']} ... {g[-1]['name']}")
    print(f"\n-- Largest {len(largest)} files --")
    for f in largest:
        print(f"  {human(f['size']):>10}  {f['rel']}")
    print(f"\nPotential reclaim (duplicates + temp): "
          f"{human(dup_reclaim + temp_total)}")

    manifest = []
    if args.quarantine:
        qdir = Path(args.quarantine).expanduser().resolve()
        if qdir == root or root in qdir.parents:
            sys.exit("Quarantine dir must be OUTSIDE the scanned folder.")
        for g in dups:
            for f in g["files"][1:]:  # never move the kept original
                dest = qdir / f["rel"]
                dest.parent.mkdir(parents=True, exist_ok=True)
                if dest.exists():
                    dest = dest.with_name(dest.stem + "__dup" + dest.suffix)
                shutil.move(str(f["path"]), str(dest))
                manifest.append({"from": str(f["path"]), "to": str(dest),
                                 "sha256": g["sha256"], "size": f["size"]})
        qdir.mkdir(parents=True, exist_ok=True)
        (qdir / "quarantine-manifest.json").write_text(
            json.dumps(manifest, indent=2))
        print(f"\nMoved {len(manifest)} duplicate copies to {qdir} "
              f"(manifest: quarantine-manifest.json). Nothing deleted.")
    else:
        print("\nDry-run: nothing moved or deleted. "
              "Use --quarantine DIR to move duplicate copies safely.")

    if args.json:
        report = {
            "root": str(root), "file_count": len(files), "total_bytes": total,
            "duplicate_groups": [
                {"sha256": g["sha256"], "size_each": g["size_each"],
                 "keep": g["files"][0]["rel"],
                 "copies": [f["rel"] for f in g["files"][1:]],
                 "reclaimable": g["reclaimable"]} for g in dups],
            "temp_files": [{"rel": f["rel"], "size": f["size"]} for f in temp],
            "burst_groups": [[f["rel"] for f in g] for g in bursts],
            "largest": [{"rel": f["rel"], "size": f["size"]} for f in largest],
            "potential_reclaim_bytes": dup_reclaim + temp_total,
            "quarantine_moves": manifest,
        }
        Path(args.json).write_text(json.dumps(report, indent=2))
        print(f"JSON report: {args.json}")


if __name__ == "__main__":
    main()
