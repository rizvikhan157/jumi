"""On-device LLM seam for Jumi beast (video roadmap, adapted - not copied).

Own model loads here later (Jumi^2 fine-tune; the legacy jumi-1 slot is
retained for older manifests/tests). Until a GGUF file is present
and loaded, this module is an HONEST slot: it validates the model manifest,
reports footprint/backend, and proposes nothing. It never networks, never
fabricates, never invents a completion.

Target family (video list): Hermes 2.5 7B Q4_K_M, Phi-3 Mini 4B,
Llama-3 8B Q4 - 3-4 GB footprint, NPU via Android NNAPI / iOS CoreML.
"""

from __future__ import annotations

import hashlib
import os
from dataclasses import dataclass
from typing import Any

from .model import Proposal

MODEL_FAMILY = {
    "hermes-2.5-7b-q4_k_m": {"params_b": 7, "footprint_gb": 4.0, "quant": "Q4_K_M"},
    "phi-3-mini-4b": {"params_b": 4, "footprint_gb": 2.5, "quant": "Q4_K_M"},
    "llama-3-8b-q4": {"params_b": 8, "footprint_gb": 4.5, "quant": "Q4_K_M"},
    "jumi-1": {"params_b": 4, "footprint_gb": 3.0, "quant": "Q4_K_M"},
    # Jumi^2 target slots (1.5B-4B, Q4). Footprints are planning targets
    # for a later dedicated training/install phase, not measurements:
    # no weights are bundled and nothing here claims a trained model.
    "jumi-2-1.5b-q4_k_m": {"params_b": 1.5, "footprint_gb": 1.0, "quant": "Q4_K_M"},
    "jumi-2-4b-q4_k_m": {"params_b": 4, "footprint_gb": 2.6, "quant": "Q4_K_M"},
}

JUMI2_TARGET_PARAMS_B = (1.5, 4.0)


def is_jumi2_target(model_id, quant="Q4_K_M") -> bool:
    """True only for a Jumi^2 slot at a target size and Q4 quant.

    Slot readiness only: it does not imply weights exist, are trained,
    or are installed. Legacy/hand-sized ids return False.
    """
    entry = MODEL_FAMILY.get(str(model_id or ""))
    if entry is None or not str(model_id or "").startswith("jumi-2-"):
        return False
    try:
        params = float(entry.get("params_b"))
    except Exception:  # noqa: BLE001
        return False
    if params not in JUMI2_TARGET_PARAMS_B:
        return False
    return str(quant or "") in ("Q4_K_M", "Q4_0")

BACKENDS = {"android": "NNAPI", "ios": "CoreML", "windows": "DirectML", "linux": "CPU"}


@dataclass(frozen=True)
class ModelManifest:
    model_id: str
    path: str
    quant: str
    backend: str

    @property
    def footprint_gb(self) -> float:
        return float(MODEL_FAMILY.get(self.model_id, {}).get("footprint_gb", 4.0))

    def validate(self) -> str | None:
        if self.model_id not in MODEL_FAMILY:
            return "unknown_model"
        if self.quant not in ("Q4_K_M", "Q4_0", "Q8_0"):
            return "bad_quant"
        if self.backend not in BACKENDS.values():
            return "bad_backend"
        return None


class OnDeviceLLM:
    """JumiModel-compatible on-device adapter.

    `loaded=True` only when the caller hands in a runner callable, the
    manifest validates, AND the model file is present on disk (slice 17:
    loaded used to skip the file check, so a runner plus a nonexistent
    path reported loaded). Without a runner or without the file it
    behaves like UnconfiguredModel: proposes nothing.
    """

    def __init__(self, manifest: ModelManifest, runner=None, platform: str = "android",
                 expected_size_bytes=None, expected_sha256=None,
                 require_gguf_header: bool = False) -> None:
        # Slice 64: opt-in fail-closed integrity expectations. All
        # default to off, so legacy callers keep exact slice-17
        # behaviour; a real Jumi^2 file later placed in the slot can
        # be bound to its expected size/sha256/GGUF header here.
        self.manifest = manifest
        self._runner = runner
        self.platform = platform
        self.backend = BACKENDS.get(platform, "CPU")
        self._expected_size = expected_size_bytes
        self._expected_sha256 = str(expected_sha256).lower() if expected_sha256 else None
        self._require_gguf = bool(require_gguf_header)
        self._integrity_cache: tuple | None = None

    def _file_ok(self) -> bool:
        path = self.manifest.path
        if not bool(path) or not os.path.isfile(path):
            return False
        try:
            st = os.stat(path)
        except Exception:  # noqa: BLE001
            return False
        if st.st_size <= 0:
            return False
        if self._expected_size is None and self._expected_sha256 is None and not self._require_gguf:
            return True
        cache_key = (path, st.st_size, st.st_mtime_ns, self._expected_size,
                     self._expected_sha256, self._require_gguf)
        if self._integrity_cache is not None and self._integrity_cache[0] == cache_key:
            return bool(self._integrity_cache[1])
        ok = True
        if self._expected_size is not None and st.st_size != int(self._expected_size):
            ok = False
        if ok and self._require_gguf and not has_gguf_header(path):
            ok = False
        if ok and self._expected_sha256 is not None:
            try:
                ok = file_sha256(path) == self._expected_sha256
            except Exception:  # noqa: BLE001
                ok = False
        self._integrity_cache = (cache_key, ok)
        return ok

    @property
    def loaded(self) -> bool:
        return (
            self._runner is not None
            and self.manifest.validate() is None
            and file_present(self.manifest.path)
            and self._file_ok()
        )

    def status(self) -> dict[str, Any]:
        return {
            "model_id": self.manifest.model_id,
            "loaded": self.loaded,
            "backend": self.backend,
            "footprint_gb": self.manifest.footprint_gb,
            "valid": self.manifest.validate() is None,
            "reason": self.manifest.validate() or ("not_loaded" if not self.loaded else "ok"),
        }

    def propose(self, prompt: str, tools: list[dict[str, Any]]) -> Proposal:
        if not self.loaded:
            return Proposal(kind="answer", answer="")
        text = str(self._runner(prompt))
        return Proposal(kind="answer", answer=text)


def manifest_from_file(model_id: str, path: str, quant: str = "Q4_K_M", platform: str = "android") -> ModelManifest:
    return ModelManifest(
        model_id=model_id,
        path=path,
        quant=quant,
        backend=BACKENDS.get(platform, "CPU"),
    )


def file_present(path: str) -> bool:
    return bool(path) and os.path.isfile(path)


def file_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def has_gguf_header(path: str) -> bool:
    try:
        with open(path, 'rb') as fh:
            return fh.read(4) == b'GGUF'
    except Exception:
        return False
