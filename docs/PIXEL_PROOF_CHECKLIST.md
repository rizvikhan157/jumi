# Jumi Pixel proof checklist (current)

This checklist replaces the stale M4 document
(`docs/INSTALL_AND_VERIFY_M4.md`, build `4.0.0-dev33`, 2026-11-21,
old Drive link and old CI run — do not use it for current builds).

**No device proof exists yet.** CI builds and tests the code, but
nobody has run the current build on a real phone. This sheet is
the exact procedure that would create the first real proof. It
claims nothing by itself.

Always test the APK from the CI run whose `head_sha` equals the
exact commit_sha you mean to prove (verify it on GitHub Actions for
`feat/jumi-beast-architecture`, and for `main` once main is brought
to the same HEAD). The steps below are written for any current run
of `.github/workflows/android-build.yml`; record the exact
commit_sha, ci_run and apk_sha256 you actually tested.

## 1. Get the APK for the exact commit

1. Open the GitHub Actions run for the commit under test
   (`rizvikhan157/jumi` → Actions → the run on
   `feat/jumi-beast-architecture`; check the run's commit SHA
   matches the commit you intend to test).
2. Download the artifact **`jumi-voice-debug-apk-lite`** — this is
   the recommended Pixel build (arm64, smaller, sideloadable).
   The full artifact `jumi-voice-debug-apk` also exists; both are
   debug-signed and neither contains the English ASR model
   (excluded since slice 11, see THIRD_PARTY_NOTICES.md).
3. Unzip the artifact; the APK inside is `app-debug.apk`.

## 2. Verify the checksum before installing

CI prints the SHA-256 in the **Report lite APK** step log
(and **Report APK** for the full build). Compare it with your
downloaded file:

- Linux/macOS: `sha256sum app-debug.apk` (macOS: `shasum -a 256 app-debug.apk`)
- Windows PowerShell: `Get-FileHash .\app-debug.apk -Algorithm SHA256`

If the hashes differ, do not install — re-download. Record the
hash in your proof notes; it identifies the exact bytes tested.

## 3. Install on the phone

1. Copy the APK to the phone (USB, Drive, or any file transfer).
2. Settings → search "Install unknown apps" → allow the source
   you tap the APK from (Files/Chrome).
3. Tap the APK → Install. Play Protect will likely warn that the
   developer is unrecognised (fresh debug key per CI build) —
   tap **More details → Install anyway**. This is expected for
   debug builds.
4. If Android says "App not installed" / "package conflicts",
   the signing key differs from the installed copy (every CI
   build gets a fresh debug key). Uninstall the old Jumi first,
   then install. Uninstalling deletes app data only — nothing
   outside the app.

## 4. Probe the installed surfaces (screenshot each)

Return screenshots plus the exact reply text you saw. A probe
that fails is a valid result — record it, do not work around it
silently.

1. **Clean chat opens.** Cold start shows the welcome bubble and
   composer (Send, Call beside it, +). No tiles over the chat.
2. **Typed chat turn.** Type a plain message, tap Send. Record
   the exact reply/status. (No trained Jumi2 model is installed;
   an honest limited/`no model configured` answer is the
   expected shape, not a crash or a hang.)
3. **Voice path.** Tap `+` or Call → grant microphone only if
   prompted → use the voice test flow ("Hey Jumi" wake /
   TEST VOICE). Screenshot the Heard/Said lines. Note: Bangla
   ASR + wake word are bundled; English ASR is absent by
   license gate — an English-passthrough or Bangla-fallback
   result is recorded as-is.
4. **Confirmation gate.** Trigger any confirm-gated action the
   build offers (for example a note write or a link open):
   confirm once and verify it executed; restart the prompt and
   deny once and verify nothing executed.
5. **Confined notes.** Create/list a note through chat if the
   runtime offers it; screenshot the result. Notes stay in the
   app-private store.
6. **Photo picker (Slice 109).** Details → Privacy & ownership →
   "Add a photo (you pick)" → pick one image → expect
   "Photo saved privately as picked-…". Then ask Jumi to find/
   list photos: expect metadata only (name/format/bytes/hash),
   never a description of the image. Cancel the picker once and
   verify nothing was saved. No photo permission should be
   requested at any point.
7. **Search + relay honesty.** In Details, Web search shows
   configured: no and Relay shows configured: no on a fresh
   install. Optionally save an invalid search template (for
   example `http://example.com/{query}`) and verify it is
   refused and search stays off. Do not enter a real template
   or endpoint for this proof — live search/relay need the
   owner's own provider values, supplied later.
8. **Secure box.** Open the secure input sheet from a gated
   prompt if offered; verify the entered value is not shown in
   chat or logs (screenshot the sheet state only, never the
   secret itself).

## 5. What to send back

- Phone model + Android version
- Commit SHA tested + CI run link/number
- APK SHA-256 (from step 2) — must match the CI log
- Screenshots for probes 1–8 (or the exact failure text)
- Anything that crashed, hung, or requested an unexpected
  permission

## 6. Feature-specific device proofs (same APK, after probes 1-8)

These case ids are the code-side harness in
`jumi_runtime/device_proof.py` (`PROOF_CASES`). Every id below must
match that module exactly. Run them in order on the same APK as
probes 1-8. For every case, record: commit_sha, ci_run, apk_sha256,
device_model, android_version, evidence_refs (screenshots/video or
log refs), steps_taken (the exact steps you ran), result (passed, or
the exact failure text). No confidence language replaces evidence:
a case counts only when all fields are present and well-formed.

1. `pixel-install-smoke` — install + probes 1-8 above on one phone.
2. `pocket-repo-link-run` — paste a small compatible public https repo
   link, inspect first, approve only the isolated run, network off
   by default, record the on-device result or kill-switch stop.
3. `copilot-proof-1-background` — start a supported local repo-analysis
   task, leave Jumi, use another app, return and verify progress and
   results (plus the foreground notification while away).
4. `copilot-proof-2-takeover` — supported interactive task with
   explicit consent; take control mid-task and verify Jumi stops
   driving input immediately, with no conflicting inputs.
5. `live-view-honesty` — no consent means unavailable/consent-required
   preview (never a fake image); with consent the timeline shows
   actions/results; Pause/Resume/Stop/Continue-in-Background work.
6. `network-two-phone-project` — both phones on the same commit:
   pair/pin, shared project grant only, one sync entry verified on
   the other phone, then revoke and verify sync is refused.
7. `deep-phone-control-setup` — owner enables only the required
   Android Settings toggles once (no password, no silent enablement),
   sets one distraction limit, per-session screen consent only for a
   screen task, then revoke-all and verify everything cleared.

## 7. What this proof would and would not mean

Passing this checklist proves the current build installs and
the probed surfaces behave on that Pixel. It does **not** prove
a trained Jumi2 model (slot stays empty until real weights are
installed later), live web search, a live relay server, vision/
describe-photo, or licensed English ASR — those remain gated on
owner-supplied provider values, assets and later stages. No
parity claim follows from a device install alone.
