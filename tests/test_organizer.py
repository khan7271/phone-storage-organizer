#!/usr/bin/env python3
"""Synthetic test for organizer.py — no personal files involved."""
import json, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

def main():
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        data, quar = td / "phone-export", td / "quarantine"
        (data / "DCIM").mkdir(parents=True)
        (data / "Download").mkdir()
        photo = b"P" * 1_900_000
        (data / "DCIM" / "IMG_20260101_120001.jpg").write_bytes(photo)
        (data / "Download" / "IMG_20260101_120001 (1).jpg").write_bytes(photo)
        (data / "Download" / "copy-of-photo.jpg").write_bytes(photo)
        for i in range(2, 5):
            (data / "DCIM" / f"IMG_20260101_12000{i}.jpg").write_bytes(b"X" * (1000 * i))
        (data / "Download" / "movie.part").write_bytes(b"M" * 500_000)
        (data / "Download" / "app.cache").write_bytes(b"C" * 300_000)

        report = td / "report.json"
        subprocess.run([sys.executable, str(ROOT / "organizer.py"), str(data),
                        "--json", str(report), "--quarantine", str(quar)],
                       check=True, capture_output=True, text=True)
        r = json.loads(report.read_text())
        assert len(r["duplicate_groups"]) == 1, r["duplicate_groups"]
        assert r["duplicate_groups"][0]["reclaimable"] == 2 * len(photo)
        assert len(r["temp_files"]) == 2
        assert len(r["burst_groups"]) == 1
        assert len(r["quarantine_moves"]) == 2
        # Original kept, nothing deleted: 7 files in, 5 stay + 2 quarantined
        assert (data / r["duplicate_groups"][0]["keep"]).exists()
        assert (quar / "quarantine-manifest.json").exists()
        print("All tests passed ✅")

if __name__ == "__main__":
    main()
