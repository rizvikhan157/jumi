"""On-device LLM seam for Jumi beast (video roadmap, adapted - not copied).

Own model loads here later (Jumi-1 fine-tune). Until a GGUF file is present
and loaded, this module is an HONEST slot: it validates the model manifest,
reports footprint/backend, and proposes nothing. It never networks, never
fabricates, never invents a completion.

Target family (video list): Hermes 2.5 7B Q4_K_M, Phi-3 Mini 4B,
Llama-3 8B Q4 - 3-4 GB footprint, NPU via Android NNAPI / iOS CoreML.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any

from .model import Proposal

MODEL_FAMILY = {
    "hermes-2.5-7b-q4_k_m": {"params_b": 7, "footprint_gb": 4.0, "quant": "Q4_K_M"},
    "phi-3-mini-4b": {"params_b": 4, "footprint_gb": 2.5, "quant": "Q4_K_M"},
    "llama-3-8b-q4": {"params_b": 8, "footprint_gb": 4.5, "quant": "Q4_K_M"},
    "jumi-1": {"params_b": 4, "footprint_gb": 3.0, "quant": "Q4_K_M"},
}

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

    def __init__(self, manifest: ModelManifest, runner=None, platform: str = "android") -> None:
        self.manifest = manifest
        self._runner = runner
        self.platform = platform
        self.backend = BACKENDS.get(platform, "CPU")

    @property
    def loaded(self) -> bool:
        return (
            self._runner is not None
            and self.manifest.validate() is None
            and file_present(self.manifest.path)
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
