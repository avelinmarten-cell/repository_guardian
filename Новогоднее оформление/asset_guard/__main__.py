"""Поддержка запуска через `python -m asset_guard`."""

from .cli import run_entrypoint

if __name__ == "__main__":
    raise SystemExit(run_entrypoint())
