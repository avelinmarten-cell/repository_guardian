"""Удобный запуск утилиты из любой папки и по кнопке Run в VS Code."""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = str(Path(__file__).resolve().parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from asset_guard.cli import run_entrypoint

if __name__ == "__main__":
    raise SystemExit(run_entrypoint())
