#!/usr/bin/env python3
"""Mock-adb tests for pc_agent: no phone, no adb needed."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pc-agent"))
import pc_agent  # noqa: E402

MOCK = """\
5242880\t/sdcard/DCIM/Camera/IMG_20260101_120001.jpg
5242880\t/sdcard/Download/IMG_20260101_120001.jpg
5242880\t/sdcard/DCIM/Camera/IMG_20260101_120002.jpg
5242880\t/sdcard/DCIM/Camera/IMG_20260101_120003.jpg
5242880\t/sdcard/DCIM/Camera/IMG_20260101_120004.jpg
104857600\t/sdcard/Movies/big-video.mp4
204800\t/sdcard/Android/data/app/cache/thumb.cache
102400\t/sdcard/Download/file.part
bad line without size
"""


def main():
    entries = pc_agent.parse_listing(MOCK)
    assert len(entries) == 8, entries
    report = pc_agent.analyze(entries)
    assert report["total_files"] == 8
    assert len(report["duplicate_candidates"]) == 1, report["duplicate_candidates"]
    assert report["duplicate_reclaimable_if_exact_bytes"] == 5242880
    assert len(report["temp_cache_files"]) == 2
    assert report["largest_files"][0]["path"].endswith("big-video.mp4")
    assert len(report["burst_groups"]) == 1, report["burst_groups"]

    # adb-missing path gives install instructions, not a crash
    assert "platform-tools" in pc_agent.adb_missing_message()
    # unauthorized guidance
    assert "Allow" in pc_agent.device_guidance([("abc", "unauthorized")])
    # unsafe remote path rejected
    try:
        pc_agent.safe_remote_path("/sdcard/../etc")
        raise AssertionError("unsafe path accepted")
    except ValueError:
        pass

    # CLI mock mode end-to-end
    with tempfile.TemporaryDirectory() as td:
        listing = Path(td) / "listing.txt"
        listing.write_text(MOCK, encoding="utf-8")
        out = Path(td) / "report.json"
        proc = subprocess.run(
            [sys.executable, str(ROOT / "pc-agent" / "pc_agent.py"),
             "--mock-listing", str(listing), "--json", str(out)],
            capture_output=True, text=True)
        assert proc.returncode == 0, proc.stderr
        data = json.loads(out.read_text(encoding="utf-8"))
        assert data["total_files"] == 8

        # PC-backup quarantine: exact dup moved, original stays, no delete
        backup = Path(td) / "backup"
        (backup / "a").mkdir(parents=True)
        (backup / "b").mkdir(parents=True)
        (backup / "a" / "photo.jpg").write_bytes(b"same-content")
        (backup / "b" / "photo.jpg").write_bytes(b"same-content")
        (backup / "a" / "unique.jpg").write_bytes(b"unique")
        moves = pc_agent.quarantine_pc_backup(backup, Path(td) / "quarantine")
        assert len(moves) == 1
        assert (backup / "a" / "photo.jpg").exists()
        assert (backup / "a" / "unique.jpg").exists()

    print("ALL TESTS PASS")


if __name__ == "__main__":
    main()
