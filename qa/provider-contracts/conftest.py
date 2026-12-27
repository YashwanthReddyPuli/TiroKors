"""Test configuration for TK-16 offline AI provider contract QA."""

from __future__ import annotations

import sys
import types
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[2] / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

# app.matching imports app.documents.tailoring, which triggers app.documents.__init__ -> pdf.py
# -> top-level `import cairocffi`. Stub cairocffi only when absent locally so offline matching
# tests can run on Windows without native Cairo DLLs.
try:
    import cairocffi  # noqa: F401
except (ModuleNotFoundError, OSError):
    sys.modules.setdefault("cairocffi", types.ModuleType("cairocffi"))
