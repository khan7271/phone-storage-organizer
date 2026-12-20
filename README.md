# Phone Storage Organizer

**Phone storage full? Digging through the gallery for duplicates is painful.**
This tool scans your exported phone folder and reports duplicates,
temp/cache files, and burst photo groups — **it deletes nothing.**

An AI-assisted, safety-first tool to reclaim phone storage. It scans an
exported phone folder (DCIM, Downloads, WhatsApp media, …) and reports
exactly what is wasting space — without ever deleting a file.

## Features

- **Exact duplicates** — SHA-256 verified, with reclaimable space per group
- **Temp / cache-like files** — `.tmp`, `.part`, `.cache`, thumbnail folders, …
- **Burst / similar-name photo groups** — `IMG_...120001` … `IMG_...120004`
- **Largest files** — see what actually eats your storage
- **JSON report** — machine-readable output for further automation
- **Zero dependencies** — Python 3 standard library only, nothing to install

## Safety rules (non-negotiable)

1. **Never deletes.** Dry-run report by default.
2. `--quarantine DIR` only **moves** duplicate copies into a quarantine
   folder, with a manifest (`quarantine-manifest.json`) so every move can
   be undone.
3. **The original always stays.** One copy of every duplicate group is kept.
4. Duplicates are **SHA-256 exact matches** — never "looks similar, probably
   safe". Similar/burst photos are only reported, never moved.
5. **Privacy:** run it locally on your own PC. Your photos never leave your
   machine.

## Usage

```bash
# 1. Copy a folder from your phone to your PC (e.g. DCIM or Download)
# 2. Dry-run report — nothing is moved or deleted
python3 organizer.py ~/phone-export

# 3. Also write a JSON report
python3 organizer.py ~/phone-export --json report.json

# 4. Move duplicate copies to quarantine (originals untouched)
python3 organizer.py ~/phone-export --quarantine ~/quarantine

# Show more of the largest files
python3 organizer.py ~/phone-export --top 30
```

Example output from the test run: [`examples/sample-report.json`](examples/sample-report.json)

## Test

```bash
python3 tests/test_organizer.py
```

Creates a synthetic folder (duplicates, temp files, burst photos), runs the
organizer, and verifies the report and quarantine behaviour.

## Roadmap

- [x] **Phase 1 — MVP:** duplicate/temp/burst scan, dry-run report, quarantine
- [ ] **Phase 2 — Real-folder test:** run on a real phone export, publish numbers
- [x] **Phase 3 — Local PC agent:** ADB phone scan + local AI image
      classification (Ollama + Gemma: screenshot / document / blurry / similar),
      100% offline, photos never uploaded
- [ ] **Phase 4 — Build in public:** post series + Shorts with
      before/after results

Full plan: [`PLAN.md`](PLAN.md)

## Why?

Phone storage fills up with duplicate downloads, forwarded media, temp files
and burst shots. Gallery apps make you check thousands of photos by hand.
This tool does the boring analysis in seconds and shows you the numbers —
you stay in control of every deletion.

## License

MIT — see [LICENSE](LICENSE).
## Phase 3 — PC agent (done)

Connect your phone to your PC with USB debugging and get a full storage
report **without downloading any photo/video content first** — the agent
reads only the file listing (names + sizes) over `adb`:

- Duplicate candidates (same size + name), temp/cache, largest files,
  burst photo groups → `phone-report.json`
- Optional `--pull /sdcard/DCIM` copies a folder to a PC backup with a
  SHA-256 manifest verifying every file
- Quarantine works on the PC backup only. **v1 never deletes from the phone**

Step-by-step guide: [`GUIDE.md`](GUIDE.md)

```bash
cd pc-agent
./run.sh            # Linux/Mac
# Windows: double-click run.bat, or:  py pc_agent.py
```
