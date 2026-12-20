# Connect your phone and get a storage report — step by step

This guide lets you scan your phone's storage from your own PC and get a
report: duplicate candidates, temp/cache files, largest files, and burst
photo groups. **Nothing is deleted from your phone.** This is v1 — report
only, plus an optional backup to your PC. A deletion phase comes later,
only with your permission.

## What you need

- A PC (Windows / Linux / Mac)
- A USB data cable (a charge-only cable will not work)
- Python 3 (free): https://www.python.org/downloads/
  - On Windows, tick **"Add python.exe to PATH"** during installation
- Android platform-tools (free, official from Google):
  https://developer.android.com/tools/releases/platform-tools

## Step 1: Enable Developer options on your phone

1. Open **Settings** on your phone
2. Go to **About phone**
3. Tap **Build number** **7 times**
4. You will see "You are now a developer". Enter your PIN if asked

## Step 2: Turn on USB debugging

1. Go back to Settings and open **System → Developer options**
   (on some phones, searching "Developer options" in Settings works)
2. Turn the **USB debugging** switch **ON**

## Step 3: Put platform-tools on your PC

1. Download the zip for your PC from the link above
   (Windows: `platform-tools-latest-windows.zip`)
2. Unzip it and put the `platform-tools` folder **inside** the `pc-agent`
   folder, so it looks like:
   `pc-agent/platform-tools/adb.exe` (Windows) or `pc-agent/platform-tools/adb`
   - Or add the folder to your PATH — the script will find it either way

## Step 4: Connect your phone to your PC

1. Connect the phone to the PC with the USB cable and keep the phone **unlocked**
2. Tap **Allow** on the **"Allow USB debugging?"** prompt on your phone
   (tick "Always allow from this computer" to skip this next time)

## Step 5: Run the report

**Windows:** open the `pc-agent` folder and double-click `run.bat`.
Or in Command Prompt / PowerShell:

```
cd pc-agent
py pc_agent.py
```

**Linux / Mac:** in a terminal:

```
cd pc-agent
./run.sh
```

The first listing can take a few minutes if you have many files.
No content is downloaded — only file names and sizes come over.

## What the report shows

A summary on screen and the full report in `phone-report.json`:

- Total files and total size
- **Duplicate candidates** — file groups with the same size and same name,
  and how much space could be freed if they are exact duplicates
  (a listing alone does not prove that, so nothing is moved)
- **Temp/cache files** — `.tmp`, `.part`, thumbnail caches, etc.
- **Largest files** — what is actually eating your storage
- **Burst photo groups** — similar photos taken in quick succession

## Optional: back up to your PC (with SHA-256 verification)

To copy a folder to your PC and verify it:

```
py pc_agent.py --pull /sdcard/DCIM --backup-dir phone-backup
```

On Linux/Mac use `python3` instead of `py`. When the backup finishes,
`phone-backup/backup-manifest.json` holds the SHA-256 of every file —
proof that the copy is intact.

To move exact-duplicate copies inside the backup into a separate folder
(PC side only, never on the phone):

```
py pc_agent.py --backup-dir phone-backup --quarantine-backup quarantine
```

## Safety — what will never happen

1. **No deletion from your phone.** v1 has no deletion code at all.
2. Nothing is moved without a backup. Backup first, SHA-256 verify, then
   anything else.
3. Quarantine means **moving, not deleting** — a manifest is kept, so every
   move can be undone.
4. The original file always stays; only extra duplicate copies are moved.
5. Your photos/videos stay on your PC and are never uploaded anywhere.

## Troubleshooting

- **"adb not found"** → check Step 3 again: is the `platform-tools` folder
  inside `pc-agent`?
- **"No phone found"** → is it a data cable? Is USB debugging ON?
  Is the phone unlocked?
- **"unauthorized"** → tap Allow on the prompt on your phone screen
- **Python not found (Windows)** → reinstall Python with
  "Add python.exe to PATH" ticked, or use the `py` command
