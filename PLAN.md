# AI Phone Storage Organizer — Our Plan

Inspired by Faiyaz Khan's Facebook post: phone storage is full, digging
through the gallery is painful, so use an AI agent to analyze the phone's
files, find duplicates/temp/similar photos, and free up storage. Privacy:
analyze with local AI (Ollama + Gemma) on your own PC, never upload
personal photos anywhere.

**Verdict: yes, we can build this. The idea is genuinely great** — but one
honest thing must be understood first: what Muse (I) can do, and what I
cannot.

---

## 1. What I can and cannot do (honest)

### What I can do from the Muse VM
- If you export a phone folder (DCIM / Download / WhatsApp media) and give
  it to me or upload it, I can scan it and produce a report of duplicates,
  large files, temp/cache, and burst photo groups. **The MVP is ready —
  see below.**
- Building scripts/tools, testing, preparing reports, writing content —
  all of that I can do.
- Some data is available from a paired device (contacts/calendar/photo
  library search), but **there is no access to scan or delete the phone's
  full storage.**

### What I cannot do (for now)
- **I cannot reach into your phone's storage and delete or move files
  directly.** The Muse VM is not your phone. Controlling a phone over ADB
  requires **your own PC + USB cable + USB debugging on** — the script has
  to run on that PC; I cannot run it remotely.
- Android itself blocks app data (WhatsApp databases, in-app caches) — no
  one can reach it without root, and Faiyaz could not either. What he did
  was analyze shared storage (photos/videos/downloads).

### So the real path
I **build the tool**, and you run it on your PC (or export a folder and
give it to me). Tool-building and brains = mine; hands on the phone =
yours. That is Faiyaz's model too: his agent ran on his own PC.

---

## 2. Architecture — 3 options

### Option A: Muse-assisted cleanup (possible today, $0)
1. You copy a DCIM/Download folder from your phone to your PC, zip it, and
   give it to me (or in parts, if it is large).
2. I run `organizer.py` and produce a report: how many GB of duplicates,
   how much temp, which burst groups, which large files.
3. You read the report and say what goes and what stays.
4. I prepare a quarantine list, and you move/delete accordingly on your
   phone/PC.
- **Pros:** start today, nothing to install.
- **Cons:** large folders take time to upload; you have to hand me
  personal photos (a privacy trade-off — the thing Faiyaz avoided).

### Option B: Local PC agent script (the Faiyaz model, best long-term)
1. I prepare a ready script pack (Python, free, open).
2. You connect your phone to your PC over USB and run the script — the
   phone's file list comes over ADB, analysis happens on the PC, and
   **photos never leave it.**
3. Optionally, local AI image classification with Ollama + Gemma (free,
   local): screenshot / document / selfie / blurry — sorted by category.
4. Report + quarantine folder; deletion only with your approval.
- **Pros:** 100% privacy, works on large storage, reusable, perfect for
  content (the "I built it myself" story).
- **Cons:** you need a PC, first setup takes 30–60 minutes, USB debugging
  must be turned on. No PC? Then Option A.

### Option C: Android app (later, as a product)
- An "AI Storage Cleaner" type app on the Play Store — but that market
  already has thousands of apps, and Google's policy is strict (file
  access permissions). Not now. First solve our own problem with B plus
  content; think about this later if an audience forms.

**My recommendation: test with A today, then build B.** Not C, for now.

---

## 3. Safety rules (non-negotiable)

1. **No file is ever deleted directly.** Move it to a quarantine folder
   first, keep it 7–30 days, then you delete it yourself.
2. **Nothing without a verified backup.** Before any move/delete, verify
   with SHA-256 that a copy of the original exists (Faiyaz did exactly
   this).
3. **The original always stays.** Keep 1 copy of each duplicate group; the
   rest can go. (The MVP currently keeps the alphabetically first one —
   improvement: prioritize the DCIM/original path, so the real file stays
   instead of "big-video-backup".)
4. **Dry-run first.** Report only at first; move only after you read it
   and say yes.
5. **Personal files never leave** (in Option B). Even if you hand them
   over in Option A, I will not keep the files after making the report.
6. No touching the insides of WhatsApp/apps — shared storage only.

---

## 4. Phase plan

**Phase 1 — MVP (DONE, today):** `organizer.py` ready + tests passing.
Duplicates (SHA-256), large files, temp/cache, burst groups, dry-run
report, quarantine move + manifest. Standard library only, nothing to
install.

**Phase 2 — Test on your real folder (Option A):** you export a folder, I
produce the real report — you will see in numbers how many GB can be
freed. That tells you how useful this idea is on your phone.

**Phase 3 — Local PC agent (Option B):** ADB connection, phone scan,
local Ollama/Gemma image classification (screenshot/document/blurry/
similar), sorting into category folders, quarantine. I build the script
plus a step-by-step guide, you run it on your PC, and I fix any problems.

**Phase 4 — Content + product:** a build-in-public post series (see
below). If the audience response is good, an open-source GitHub release or
a small paid tool/guide — decide later.

---

## 5. Content / monetization angle (you are a content creator)

Faiyaz's post is the proof: people read and share this story. For you:
- **FB/X post series:** "My phone storage was full, so I built an AI agent
  and freed X GB" — before/after screenshots, with numbers. It fits your
  existing AI-news audience.
- **YouTube Shorts/Reels:** 30 seconds of before-and-after, a demo of
  finding duplicates.
- **X thread (English):** build in public, for a Web3/AI audience.
- **Income later:** GitHub open source + sponsors, or a guide/course, or a
  phone-cleanup service for others. For now the focus is solving our own
  problem + content. Keep it separate from the channel's niche (dark
  history) — this is FB/X content, not for the YouTube channel.

One caution: do not copy someone else's post; build it with our own real
numbers and story. Our tool, our result — that is what is believable.

---

## 6. MVP test result (today)

Tested on a synthetic folder (12 files, 26.9 MB):
- Duplicates: 2 groups, **11.4 MB reclaimable** (3 copies of a 1.9 MB
  photo, 2 copies of a 7.6 MB video) — exact SHA-256 matches.
- Temp/cache: 3 files, 830 KB (.part, .cache, .log).
- Burst group: 4 consecutive photos (IMG_...120001–120004) in one group.
- Quarantine run: 3 duplicate copies moved, all originals intact, a
  manifest records every move, **nothing was deleted.**

Run it: `python3 organizer.py <folder>` (dry-run report)
Move duplicates: `python3 organizer.py <folder> --quarantine <quarantine-folder>`

---

## 7. Your next step (what unlocks real phone cleanup)

Tell me one of these:
1. **Do you have a PC?** If yes, Option B — I build the ADB script pack +
   guide, you connect your phone over USB and run it. Full privacy, best
   result.
2. **No PC / want to test first?** Zip one folder from your phone
   (Download, or part of DCIM) and give it to me — I will produce the real
   report and you will see in numbers how many GB can be freed.

Both are free. No paid tool is needed.
