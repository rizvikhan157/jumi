#!/usr/bin/env bash
# Jumi M4 — fetch and verify every external build input.
#
# The model binaries are NOT committed (they are ~530 MB). This script downloads
# them and verifies each against a pinned SHA-256. A mismatch aborts the script —
# it never silently continues with a different file.
#
# Every URL below was checked to return HTTP 200 before this was committed.
#
# Usage:
#   ./scripts/fetch_deps.sh            # download + verify
#   ./scripts/fetch_deps.sh --verify   # verify only, no network
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP="$ROOT/app"
LIBS="$APP/libs"
ASSETS="$APP/src/main/assets"
SRC="$ROOT/assets-src"
CACHE="${JUMI_CACHE:-$ROOT/.cache}"

VERIFY_ONLY=0
[[ "${1:-}" == "--verify" ]] && VERIFY_ONLY=1

mkdir -p "$LIBS" "$CACHE" "$ASSETS/asr/bn" "$ASSETS/kws"

# --- pinned inputs ---------------------------------------------------------
SHERPA_VERSION="2.0.4"
SHERPA_URL="https://github.com/k2-fsa/sherpa-onnx/releases/download/v${SHERPA_VERSION}/sherpa-onnx-${SHERPA_VERSION}.aar"
SHERPA_SHA256="1a0408dd0b315e20c2f7a340476c56e5581e923f44e0dc38e9f7750640905efc"

BN_BASE="https://huggingface.co/SayedShaun/bangla-zipformer-onnx/resolve/main"
KWS_TARBALL="https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/sherpa-onnx-kws-zipformer-zh-en-3M-2025-12-20.tar.bz2"

# --- helpers ---------------------------------------------------------------
red()   { printf '\033[31m%s\033[0m\n' "$*"; }
green() { printf '\033[32m%s\033[0m\n' "$*"; }
info()  { printf '\033[36m%s\033[0m\n' "$*"; }

sha_of() { sha256sum "$1" | awk '{print $1}'; }

verify() {
  local f="$1" want="$2" label="$3"
  if [[ ! -f "$f" ]]; then
    red "MISSING  $label  ($f)"
    return 1
  fi
  local got; got="$(sha_of "$f")"
  if [[ "$got" != "$want" ]]; then
    red "MISMATCH $label"
    echo "         expected $want"
    echo "         actual   $got"
    return 1
  fi
  green "OK       $label"
  return 0
}

fetch() {
  local url="$1" out="$2"
  if [[ -f "$out" ]]; then
    info "cached   $(basename "$out")"
    return 0
  fi
  info "download $(basename "$out")"
  curl -fL --retry 3 --retry-delay 2 -o "$out.part" "$url"
  mv "$out.part" "$out"
}

# --- 1. sherpa-onnx AAR ----------------------------------------------------
if [[ $VERIFY_ONLY -eq 0 && ! -f "$LIBS/sherpa-onnx.aar" ]]; then
  fetch "$SHERPA_URL" "$CACHE/sherpa-onnx-${SHERPA_VERSION}.aar"
  cp "$CACHE/sherpa-onnx-${SHERPA_VERSION}.aar" "$LIBS/sherpa-onnx.aar"
fi
verify "$LIBS/sherpa-onnx.aar" "$SHERPA_SHA256" "sherpa-onnx.aar" || exit 1

# --- 2. Bangla ASR (zipformer transducer, int8) ----------------------------
if [[ $VERIFY_ONLY -eq 0 ]]; then
  for f in encoder decoder joiner; do
    [[ -f "$ASSETS/asr/bn/$f.onnx" ]] || \
      fetch "$BN_BASE/int8/$f.onnx" "$ASSETS/asr/bn/$f.onnx"
  done
  [[ -f "$ASSETS/asr/bn/tokens.txt" ]] || \
    fetch "$BN_BASE/tokens.txt" "$ASSETS/asr/bn/tokens.txt"
fi

# --- 3. English ASR: INTENTIONALLY NOT FETCHED (slice 11, 2026-12-14) -----
# The English whisper-small.en files have no license stated at their exact
# download source (re-checked 2026-12-14, revision
# d9533f69affd85061aee349af7fea5cb2996dbbe; no model card, no LICENSE,
# cardData null). They must not ship in a public APK until a verifiable
# license for those exact files exists there, or Jumi ships its own
# licensed conversion. Do not re-add a download for them here; see
# THIRD_PARTY_NOTICES.md Appendix 3 (English section) and the slice-11
# record in docs/DEPENDENCY_LICENSE_INVENTORY.md. The app already
# tolerates the missing English assets (Bangla fallback in JumiAsr /
# JumiVoiceInteractionSession) - the same state the lite build used.
# Slice 64 recheck (2026-12-15): still gated. The licensed k2-fsa
# sherpa-onnx release assets are fp32 and far larger: small.en tarball
# 635693775 bytes compressed (extracted larger), distil-small.en
# 453710017, tiny.en 118071777 and base.en 208576005 (tiny/base already
# rejected on accuracy evidence in JumiAsr.kt). The measured int8
# small.en (358.1 MB) still has no verifiable license at its exact
# source above. Shipping EN from the licensed source would grow the
# full APK by roughly 700 MB+, so it stays excluded; Bangla ASR and
# the wake-word path are untouched. Revisit only with a licensed,
# size-sound exact file.

# --- 4. KWS wake-word model ------------------------------------------------
if [[ $VERIFY_ONLY -eq 0 && ! -f "$ASSETS/kws/encoder-epoch-13-avg-2-chunk-16-left-64.int8.onnx" ]]; then
  fetch "$KWS_TARBALL" "$CACHE/kws.tar.bz2"
  info "extracting KWS model"
  tar xjf "$CACHE/kws.tar.bz2" -C "$CACHE"
  K="$(find "$CACHE" -maxdepth 2 -type d -name 'sherpa-onnx-kws-zipformer-zh-en-3M-*' | head -1)"
  cp "$K/decoder-epoch-13-avg-2-chunk-16-left-64.onnx"       "$ASSETS/kws/"
  cp "$K/encoder-epoch-13-avg-2-chunk-16-left-64.int8.onnx"  "$ASSETS/kws/"
  cp "$K/joiner-epoch-13-avg-2-chunk-16-left-64.int8.onnx"   "$ASSETS/kws/"
  cp "$K/tokens.txt"                                          "$ASSETS/kws/"
fi

# keywords.txt is ours, not a download.
if [[ ! -f "$ASSETS/kws/keywords.txt" ]]; then
  if [[ -f "$SRC/kws/keywords.txt" ]]; then
    cp "$SRC/kws/keywords.txt" "$ASSETS/kws/keywords.txt"
  else
    red "keywords.txt missing and no copy in assets-src/"
    exit 1
  fi
fi

# --- 5. verify everything against the committed manifest -------------------
info "verifying all assets against ASSET_SHA256SUMS.txt"
if [[ ! -f "$ROOT/ASSET_SHA256SUMS.txt" ]]; then
  red "ASSET_SHA256SUMS.txt missing — cannot verify assets"
  exit 1
fi
if ! ( cd "$ASSETS" && sha256sum -c "$ROOT/ASSET_SHA256SUMS.txt" ); then
  red "assets do NOT match the manifest"
  exit 1
fi
green "OK       all assets match ASSET_SHA256SUMS.txt"

green "all build inputs present and verified"
