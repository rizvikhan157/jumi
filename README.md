# Jumi — Local-first Personal AI Agent

Public source repository for the Jumi M4 voice work. The Android
voice app lives in `platform/android-voice/` and is built by the
GitHub Actions workflow at `.github/workflows/android-build.yml`.
The opaque-packet cloud relay lives in `tools/cloudflare-relay/`
(protocol v3, bearer-token authenticated - see `SECURITY.md`).

Model binaries are not committed;
`platform/android-voice/scripts/fetch_deps.sh` downloads and
SHA-256-verifies them. Vulnerability reports: see `SECURITY.md`.
