"""Test bootstrap for a plain checkout of this repository.

The Python runtime that ships on the device lives at
``platform/android-voice/app/src/main/python``. That directory is the single
canonical copy of the source; nothing here duplicates it.

Two things are needed for the approved M3 test suite to run unchanged:

* the package must be importable, and
* ``test_m0_plan_schema_matches_approved_root_schema`` reads the packaged
  schema through a ``src/`` package root.

So ``src`` is materialised as a symlink to the embedded directory when it is
absent. This is environment setup only -- no test assertion is altered.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_EMBEDDED = _ROOT / "platform" / "android-voice" / "app" / "src" / "main" / "python"
_SRC = _ROOT / "src"

if _EMBEDDED.is_dir() and not _SRC.exists():
    try:
        os.symlink(os.path.relpath(_EMBEDDED, _ROOT), _SRC, target_is_directory=True)
    except OSError:
        pass

for _candidate in (_SRC, _EMBEDDED):
    if _candidate.is_dir() and str(_candidate) not in sys.path:
        sys.path.insert(0, str(_candidate))
