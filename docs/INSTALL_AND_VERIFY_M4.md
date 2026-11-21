# Jumi M4 — Install & Verify on a Google Pixel 6

**Build:** `4.0.0-dev33` · **Package:** `dev.jumi.voice` · **Prepared:** 2026-11-21

> **Read this first.** The APK is built, tested and checksum-verified. **Nobody has run it on a
> Pixel 6 yet.** There is no phone and no `adb` in the build environment, so this document does
> not claim the voice bug is fixed on the device. Section 5 is the test that decides it.

---

## 1. Where the APK is

| Route | Link | Login? |
|---|---|---|
| **Google Drive (recommended)** | https://drive.google.com/file/d/12COrTyzVWR765blBf3fIZa3EzYJS6uMN/view | **No** |
| GitHub Release | https://github.com/rizvikhan157/jumi/releases/tag/m4-voice-fix-dev33 | Yes |
| Actions run | https://github.com/rizvikhan157/jumi/actions/runs/44869159614 | Yes |
| Direct file parts (4) | see §1.1 | **No** |

The repository is **private**, so the Actions artifact and the Release require signing in as
`rizvikhan157`. The **Google Drive copy needs no account** — it is the same 308 MB ZIP with link
sharing on, and it was verified by downloading it back and matching its SHA-256 to the build.

Release asset: `jumi-voice-m4-fix-dev33-ci-artifact.zip` (308 MB). It is the CI artifact ZIP;
`app-debug.apk` is inside it.

> **Drive may show a "can't scan this file for viruses" warning** because the file is over
> 100 MB. Tap **Download anyway**. That is normal for large files.

### 1.1 Direct file parts (no login, but not one tap)

The APK is split into four pieces because of the size limit. They must be joined before
installing, which needs a computer.

```
https://static.teamily.ai/sites/7c12531f-c314-41c0-aeeb-5c8c8fa17c30/documents/jumi-m4-apk/jumi-voice-m4-fix.apk.part00
https://static.teamily.ai/sites/7c12531f-c314-41c0-aeeb-5c8c8fa17c30/documents/jumi-m4-apk/jumi-voice-m4-fix.apk.part01
https://static.teamily.ai/sites/7c12531f-c314-41c0-aeeb-5c8c8fa17c30/documents/jumi-m4-apk/jumi-voice-m4-fix.apk.part02
https://static.teamily.ai/sites/7c12531f-c314-41c0-aeeb-5c8c8fa17c30/documents/jumi-m4-apk/jumi-voice-m4-fix.apk.part03
```

Join them (all four in one folder):

```powershell
# Windows PowerShell
cmd /c copy /b jumi-voice-m4-fix.apk.part00+jumi-voice-m4-fix.apk.part01+jumi-voice-m4-fix.apk.part02+jumi-voice-m4-fix.apk.part03 app-debug.apk
```

```bash
# macOS / Linux
cat jumi-voice-m4-fix.apk.part0* > app-debug.apk
```

Then verify the SHA-256 in §2. If it matches, the join worked.

---

## 2. Build proof and checksum

| Item | Value |
|---|---|
| CI run | `44869159614` — **SUCCESS** |
| APK | `app-debug.apk`, 504,936,374 bytes (481.5 MB) |
| ZIP | 308,498,448 bytes |
| versionCode / Name | `3` / `4.0.0-dev33` |
| minSdk / targetSdk | 26 (Android 8.0) / 34 (Android 14) |
| ABIs | `arm64-v8a`, `armeabi-v7a` (Pixel 6 = arm64-v8a) |
| Unit tests | 77 / 77 pass (48 existing + 29 new pipeline tests) |

**APK SHA-256**

```
dc2a99089354847d75649be8659105e0b20417e51d2aaab5708c875e8d7cfd60
```

**ZIP SHA-256**

```
ce4e6ce1cc20179527ceac4ae232f0e4a4b80e5355e89f59bc66341cf110cc2a
```

### Checking the checksum

```powershell
# Windows PowerShell
Get-FileHash .\app-debug.apk -Algorithm SHA256
```

```bash
# macOS
shasum -a 256 app-debug.apk
# Linux
sha256sum app-debug.apk
```

Android has no built-in checksum tool. Check it on a PC before copying the file over, or use a
file manager with a hash feature (Solid Explorer, Hash Droid). If it cannot be checked, say so
in the report rather than claiming it was verified.

### The APK really contains the fix

The built APK was unpacked and its compiled code searched. Present: `speakBlocking`,
`JumiEndpoint`, `JumiTranscriptLog`, `showSession`, `requestSession`, `tts_timeout`,
`fallback_locale_en`. The new UI strings ("Voice pipeline", "Test voice now", "Heard:", "Said:")
are in `resources.arsc`. The old broken markers (`ACTION_START_SESSION`, `MAX_COMMAND_MS`) are
gone.

---

## 3. Update, or uninstall first?

**Try installing it as an update. If Android refuses, then uninstall.** Do not uninstall
pre-emptively.

Android only allows an in-place update when the new APK is signed with the **same key** as the
installed copy. This build is signed with an **Android Debug** key generated fresh on the build
machine at 05:07 on 2026-11-21:

```
Subject:  CN=Android Debug, O=Android, C=US
Valid:    2026-11-21 -> 2056-11-13
SHA-256:  A2:4D:08:83:33:8D:E9:99:60:14:34:C7:E2:A7:56:B2:
          6C:E1:FA:28:EB:E7:16:42:C8:A5:EE:CD:32:23:E9:8D
```

| Situation | What happens |
|---|---|
| **Keys match** (old Jumi from this same build machine) | Update works. App data, settings, Always-Ready preference, mic grant and assistant role all survive. **Nothing is lost.** |
| **Keys differ** (most likely — different machine or CI run) | Update refused: *"App not installed"* / *"package conflicts with an existing package"*. Uninstall the old Jumi first. |

**What uninstalling costs.** Uninstalling deletes **all app data**: saved settings, the
Always-Ready preference, any stored transcripts, and the "default assistant" assignment. The
microphone permission and assistant role must be re-granted afterwards. **Nothing outside the
app is touched** — no photos, no other apps, no files.

There is no export feature in this build, so there is nothing to back up from inside the app.
Note down any settings changed so they can be set again.

**How to tell which case you are in without guessing:** just try the install (§4). If Android
says "App not installed" or "package conflicts", uninstall and install again.

---

## 4. Install, step by step

No computer, cable or developer tools needed. All on the phone.

### Step 1 — Get the file onto the phone
1. Open **Chrome** on the Pixel 6.
2. Open the **Google Drive link** from §1 (no GitHub account needed), or the Release page if
   signed in.
3. Tap the download arrow. If Drive warns it cannot scan the file, tap **Download anyway**.
4. You get `jumi-voice-m4-fix-artifact.zip` — 308 MB, so **use Wi-Fi**.
5. Open the **Files** app (or *Files by Google*).
6. Go to **Downloads**, tap the ZIP, choose **Extract**.
7. You now have `app-debug.apk` (481 MB) in Downloads.

### Step 2 — Allow your file manager to install apps
Android blocks installs from anything except the Play Store until allowed, per app.
1. Open **Settings**.
2. Search **"Install unknown apps"** (or *Apps → Special app access → Install unknown apps*).
3. Find the app you will install from — **Files** or **Files by Google** (or Chrome, if tapping
   the APK from the download notification).
4. Turn **ON** "Allow from this source".
5. Go back.

### Step 3 — Install
1. Open **Files → Downloads**.
2. Tap `app-debug.apk`.
3. When asked *"Do you want to install this app?"*, tap **Install**.
4. Wait. 30–90 seconds is normal for a file this size.

> **If you see "App not installed" or "package conflicts":** that is the signing-key mismatch
> from §3. Uninstall the old Jumi, then repeat this step.

### Step 4 — If Play Protect warns you
Both warnings below are **expected** for a debug-signed build that did not come from the Play
Store.

**Warning A — "Unsafe app blocked" / "Play Protect doesn't recognise this app's developer"**
1. Tap **More details** (or "Details").
2. Tap **Install anyway**.

This is normal: the app is signed with a debug key, so Google has never seen this signer. It
does not mean the app is malicious — it means Google cannot vouch for it.

**Warning B — "This app was built for an older version of Android"** → tap **OK / Install
anyway**. Harmless.

> **If Play Protect refuses outright** with no "Install anyway": *Settings → Play Store → Play
> Protect → gear icon*, temporarily turn **OFF** "Scan apps with Play Protect", install, then
> **turn it back ON immediately**.

### Step 5 — First launch
1. Open **Jumi** from the app drawer.
2. Grant the **microphone** permission when asked.
3. If Jumi is no longer the default assistant (it will not be, if you had to uninstall), open
   *Settings → Apps → Default apps → Digital assistant app* and choose **Jumi**.
4. Turn **ON** "Always-Ready Voice" in the app.

---

## 5. Voice verification procedure

No computer needed for most of this. Steps needing one are marked **[PC]**. If there is no PC,
do the steps you can and report which were skipped — **do not guess at results**.

> **Fastest signal is the app itself.** The new build has a **"Voice pipeline"** panel showing
> **Heard** (what the mic transcribed), **Said** (what Jumi replied) and **Last error**. Read
> that panel after every test — it usually answers the question without any logcat.

### Step 1 — App opens quickly
**Do:** tap the Jumi icon.
**Expect:** opens within about a second, no crash dialog.
**PASS:** it opens and the screen renders.
**FAIL:** it crashes, freezes, or shows "Jumi keeps stopping".
**Send back:** a screenshot of the crash, and the words "FATAL EXCEPTION" if visible.

### Step 2 — Jumi holds the assistant role
**Do:** *Settings → Apps → Default apps → Digital assistant app*.
**Expect:** Jumi is selected.
**PASS:** Jumi is the chosen assistant.
**FAIL:** it is Google or "None" — select Jumi, then re-check.
**[PC]** optional confirmation — should contain `dev.jumi.voice`:
```bash
adb shell settings get secure assistant
```

### Step 3 — Always-Ready arms and stays alive
**Do:** in Jumi, turn **ON** "Always-Ready Voice". Grant the mic. Leave the phone alone for
**60 seconds**.
**Expect:** a permanent notification saying Jumi is listening, still there after a minute.
**PASS:** the notification survives 60 s and the app has not crashed.
**FAIL:** the notification disappears, or "Jumi keeps stopping", or the app closes itself.
**Log line that must NOT appear** (this was Defect E):
```
ForegroundServiceDidNotStartInTimeException
```
**Send back:** whether the notification survived, and a screenshot.

### Step 4 — The main test: the full pipeline
**This is the step that proves the actual bug is fixed.**

**Do:**
1. In Jumi, tap **"Test voice now"**.
2. Wait for the listening indicator.
3. Say clearly, at normal speed: **"Hey Jumi, what is the time?"**
4. Then **stop talking** and wait.

**Expect:** within a few seconds Jumi **speaks a reply out loud**.

**PASS requires all four:**
1. You **hear** Jumi's voice. ← the only one that really matters
2. **Heard** shows roughly what you said.
3. **Said** shows a reply.
4. **Last error** says `none`.

**Log lines to look for [PC]** — this exact sequence:
```
JumiVISession: onShow flags=...
JumiVISession: capture ended reason=SILENCE speech=true speechMs=<600..4000>
JumiVISession: Transcript length=<n> banglishChanged=<bool>
JumiTts: TTS start jumi-...
JumiTts: TTS done jumi-...
JumiTts: speakBlocking done=true err=null
```

**What each line proves:**

| Line | Proves |
|---|---|
| `capture ended reason=SILENCE` | Defect B fixed — the utterance ended because *you* stopped talking, not a blind 6-second timer. |
| `speechMs` plausible for what you said | Defect C fixed — the microphone really captured speech. |
| `TTS done` + `speakBlocking done=true` | Defect A fixed — the engine reported completion instead of being killed. |
| You hear the reply | The whole chain works. |

**Fail signatures and what they mean:**

| What you see | Meaning |
|---|---|
| `capture ended reason=NO_SPEECH` | Mic captured only silence — check mic permission, or another app holds the mic. |
| `speakBlocking done=false err=tts_timeout` | The speech engine never called back — a TTS engine problem on the device. |
| `err=tts_lang_unsupported_bn` | No offline Bangla voice installed. Jumi should retry in English — if you hear English, that is a PASS with a note. |
| `fallback_locale_en` | Expected companion to the line above. Not an error. |
| **Said** shows `I heard: …` | **Expected for this build.** The AI brain is not bundled yet, so Jumi reads your words back. This still proves Mic → ASR → Response → TTS works end to end. |
| `session failure: Microphone could not be started.` | Defect C path — the mic is busy. |

**Send back:** the four panel values (Heard / Said / Last error / whether you heard audio).

### Step 5 — Always-Ready wake word
**Do:** put Jumi in the background (go to the home screen). Keep the screen **ON**. Say
**"Hey Jumi"**.
**Expect:** a listening session opens — Jumi's voice UI appears.
**PASS:** a session actually opens and starts listening.
**FAIL:** nothing happens at all.

**Log lines to look for [PC]:**
```
JumiKws: Wake phrase detected: HEY_JUMI
JumiMicService: voice session requested via assistant service
JumiVIS: showSession requested
JumiVISessionSvc: New voice session
JumiVISession: onShow flags=...
```

**Fail signature:** `assistant service unavailable; falling back to app launch` — means Jumi is
not the active assistant, or the service had not finished starting. Re-check Step 2.

**Send back:** whether anything appeared on screen.

### Step 6 — Screen-off wake (genuinely uncertain)
**Do:** lock the phone. Say **"Hey Jumi"**.
**Expect:** unknown. This depends on the phone maker's power rules and cannot be predicted from
the code.
**Record:** Did a session open? Did the screen wake? Did anything happen at all? Any
`ForegroundServiceStartNotAllowedException`?
**There is no pass/fail here.** Just report what happened. This is the one step that must be
measured, not assumed.

### Step 7 — Pause and resume
**Do:** pull down the notification. Tap **"Pause microphone"**. Then tap resume.
**Expect:** the state changes to Paused, no crash, the notification updates.
**PASS:** no crash either way, and the notification updates.
**FAIL:** the app crashes or the notification freezes.
This exercises the second Android 14 foreground-service path that was also broken.

### Step 8 — Nothing else broke
**Do:** close Jumi completely, then reopen it.
**Expect:** it opens normally, the state label is correct, and the Voice pipeline panel is still
there.
**PASS:** no crash and the panel renders.

### Step 9 — Send the evidence back
**[PC]** with the Android platform tools, phone connected by USB, USB debugging enabled:
```bash
adb logcat -d > jumi_pixel6.log
```

**No PC? That is fine.** Send instead:
- the four panel values from Step 4
- which steps passed and which failed
- a screenshot of the Voice pipeline panel after Step 4
- anything that looked wrong

---

## 6. References

| Item | Value |
|---|---|
| Fix commit | `74ce73e5dd06d569525205faabd3909d710c4c4e` (12 files, +1035 / −85) |
| Docs commit | `d53682d905b49e48f93d0cc0ce416992714e159e` |
| Install guide commit | `1530f7434ae0d7dd1fcfa766e16c8bee564346f9` |
| Base commit | `f83f6af444bc27ed5b299321b87f754c2a63c197` |
| Repository | https://github.com/rizvikhan157/jumi (private) |
| CI run | https://github.com/rizvikhan157/jumi/actions/runs/44869159614 |
| Release | https://github.com/rizvikhan157/jumi/releases/tag/m4-voice-fix-dev33 |
| Drive folder | https://drive.google.com/drive/folders/13R4lSRytVfNcymhTr8oqKSPiqlR7upFd |
| Drive APK ZIP | https://drive.google.com/file/d/12COrTyzVWR765blBf3fIZa3EzYJS6uMN/view |
| Drive guide | https://drive.google.com/file/d/12vzBhTEYWukqaMgnp-Xf03rtNbvI7Ph0/view |

**Correction to an earlier claim.** While preparing this document I first reported that the
Drive upload had failed — the connector returned HTTP 403 on several attempts. That was wrong:
one of the uploads had in fact succeeded. It was found by listing the folder, then downloading
the file back from Drive and confirming its SHA-256 matches the build exactly
(`ce4e6ce1…10cc2a`, 308,498,448 bytes, containing `app-debug.apk`). The Drive copy is real and
verified. The GitHub Release remains the authoritative source.

### What is proven, and what is not

| Claim | Status |
|---|---|
| The seven defects exist in the source, with file:line evidence | **Proven** |
| The fixes compile against the real Android 14 API | **0 errors** |
| 77 of 77 unit tests pass, including 29 new pipeline tests | **Proven** |
| CI produced a real, valid, installable APK | **Proven** |
| The built APK actually contains the fix | **Verified in the binary** |
| The Drive copy downloads and matches the build checksum | **Verified by round-trip download** |
| Jumi now works on the Pixel 6 | **Not proven — §5 decides it** |
| The AI brain answers questions | **Not in this build — reads your words back** |

### Remaining blockers

1. **On-device verification pending.** §5 must be run and its result attached before M4 is
   signed off.
2. **The brain is not bundled.** `JumiRuntime.install()` returns `null` (no embedded CPython),
   so the bridge reports Unavailable. Real task execution needs `jumi_core` embedded via
   Chaquopy + NDK — a build-environment change, not a code fix.
3. **Bangla TTS is device-dependent.** If no offline `bn-BD` voice is installed, Jumi retries
   once in English and records `fallback_locale_en` rather than staying silent.
4. **Screen-off wake is OEM-dependent.** Step 6 measures it rather than assuming it.

**Security is unchanged.** The bridge still never plans, picks a tool or executes. The raw
transcript is what the security contract sees. The wake phrase is still not authentication. No
new permissions, no network access added. No secrets, tokens or keystores are included in any
link in this document.
