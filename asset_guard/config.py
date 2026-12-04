"""Загрузка конфигурации правил и пресетов движков (default / unity / unreal)."""

from __future__ import annotations

import ast
from pathlib import Path

try:
    import tomllib  # Python 3.11+
except ModuleNotFoundError:  # pragma: no cover - фолбэк для Python 3.8–3.10
    tomllib = None  # type: ignore

from .models import RulesConfig

DEFAULT_CONFIG_TEMPLATE = """# Конфигурация TuderDev Asset Guard
# Положите этот файл как .assetguard.toml в корень репозитория проекта.

[general]
preset = "default"
ignore_dirs = [
    ".git", ".svn", ".hg", ".vs", ".idea", ".vscode", "__pycache__",
    "node_modules", "Library", "Temp", "Obj", "Build", "Builds", "Logs",
    "Intermediate", "Saved", "DerivedDataCache", "Binaries", "_ReviewRequired", "Отчёты",
]
ignore_extensions = [".meta", ".pyc", ".log", ".tmp", ".lock"]
forbidden_extensions = [".psd", ".blend1", ".bak", ".swp", ".ds_store", ".db"]

[naming]
# "snake_case", "pascal_case", "kebab_case", "any"
style = "snake_case"
allow_cyrillic = false
allow_spaces = false
max_length = 64
banned_words = [
    "final", "new", "copy", "temp", "tmp", "test", "draft",
    "backup", "old", "untitled", "финал", "финальный", "финальная",
    "новый", "новая", "копия", "тест", "безымянный",
]
ignore_filenames = ["README.md", "LICENSE", ".gitignore", ".gitattributes", ".assetguard.toml"]
custom_regex = ""

[naming.prefixes]
enabled = false

[weights]
default_max_mb = 15.0
texture_max_mb = 5.0
audio_max_mb = 10.0
model_max_mb = 20.0
video_max_mb = 50.0

[textures]
max_width = 2048
max_height = 2048
require_power_of_two = true
npot_exempt_dirs = ["ui", "icons", "fonts", "screenshots"]
max_vram_mb = 32.0

[duplicates]
check_exact = true
check_case_collisions = true
min_size_bytes = 1
"""


def apply_preset(config: RulesConfig, preset_name: str) -> RulesConfig:
    """Применяет встроенный пресет под игровой движок."""
    preset = preset_name.lower().strip()
    config.preset = preset

    if preset == "unreal":
        config.naming_style = "pascal_case"
        config.prefixes_enabled = True
        config.category_prefixes = {
            "texture": ["T_"],
            "model": ["SM_", "SK_", "A_"],
            "audio": ["SFX_", "BGM_", "VO_", "S_"],
        }
        config.ignore_dirs.update({"Intermediate", "Saved", "DerivedDataCache", "Binaries"})
    elif preset == "unity":
        config.naming_style = "snake_case"
        config.prefixes_enabled = False
        config.ignore_extensions.add(".meta")
        config.ignore_dirs.update({"Library", "Temp", "Obj", "Build", "Builds", "Logs"})
        config.npot_exempt_dirs.update({"ui", "sprites", "icons"})
    else:
        config.preset = "default"

    return config


def _fallback_parse_toml(text: str) -> dict:
    """Простой парсер TOML для совместимости с Python 3.8–3.10 (если нет tomllib)."""
    data: dict = {}
    current = data
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].split("#", 1)[0].strip()
        i += 1
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            sec_path = [part.strip() for part in line[1:-1].split(".") if part.strip()]
            current = data
            for part in sec_path:
                current = current.setdefault(part, {})
            continue
        if "=" in line:
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip()
            while val.startswith("[") and not val.endswith("]") and i < len(lines):
                next_part = lines[i].split("#", 1)[0].strip()
                i += 1
                val += " " + next_part
            if val == "true":
                parsed = True
            elif val == "false":
                parsed = False
            else:
                try:
                    parsed = ast.literal_eval(val)
                except Exception:
                    parsed = val.strip('"\'')
            current[key] = parsed
    return data


def _load_toml_file(path: Path) -> dict:
    if tomllib is not None:
        with path.open("rb") as fh:
            return tomllib.load(fh)
    return _fallback_parse_toml(path.read_text(encoding="utf-8"))


def load_config(
    root: Path,
    config_path: Path | None = None,
    preset_override: str | None = None,
) -> RulesConfig:
    """Читает конфиг из TOML-файла (если найден) и применяет пресет."""
    cfg = RulesConfig()
    target_cfg = config_path if config_path else (root / ".assetguard.toml")

    if target_cfg.is_file():
        raw = _load_toml_file(target_cfg)

        general = raw.get("general", {})
        if "preset" in general:
            apply_preset(cfg, str(general["preset"]))
        if "ignore_dirs" in general:
            cfg.ignore_dirs = set(general["ignore_dirs"])
        if "ignore_extensions" in general:
            cfg.ignore_extensions = {e.lower() for e in general["ignore_extensions"]}
        if "forbidden_extensions" in general:
            cfg.forbidden_extensions = {e.lower() for e in general["forbidden_extensions"]}

        naming = raw.get("naming", {})
        if "style" in naming:
            cfg.naming_style = str(naming["style"]).lower()
        if "allow_cyrillic" in naming:
            cfg.allow_cyrillic = bool(naming["allow_cyrillic"])
        if "allow_spaces" in naming:
            cfg.allow_spaces = bool(naming["allow_spaces"])
        if "max_length" in naming:
            cfg.max_name_length = int(naming["max_length"])
        if "banned_words" in naming:
            cfg.banned_words = [str(w).lower() for w in naming["banned_words"]]
        if "ignore_filenames" in naming:
            cfg.ignore_filenames = set(naming["ignore_filenames"])
        if "custom_regex" in naming:
            cfg.custom_regex = str(naming["custom_regex"])

        prefixes = naming.get("prefixes", {})
        if "enabled" in prefixes:
            cfg.prefixes_enabled = bool(prefixes["enabled"])
        for key in ("texture", "audio", "model"):
            if key in prefixes:
                cfg.category_prefixes[key] = list(prefixes[key])

        weights = raw.get("weights", {})
        if "default_max_mb" in weights:
            cfg.default_max_mb = float(weights["default_max_mb"])
        if "texture_max_mb" in weights:
            cfg.texture_max_mb = float(weights["texture_max_mb"])
        if "audio_max_mb" in weights:
            cfg.audio_max_mb = float(weights["audio_max_mb"])
        if "model_max_mb" in weights:
            cfg.model_max_mb = float(weights["model_max_mb"])
        if "video_max_mb" in weights:
            cfg.video_max_mb = float(weights["video_max_mb"])

        textures = raw.get("textures", {})
        if "max_width" in textures:
            cfg.max_texture_width = int(textures["max_width"])
        if "max_height" in textures:
            cfg.max_texture_height = int(textures["max_height"])
        if "require_power_of_two" in textures:
            cfg.require_power_of_two = bool(textures["require_power_of_two"])
        if "npot_exempt_dirs" in textures:
            cfg.npot_exempt_dirs = {d.lower() for d in textures["npot_exempt_dirs"]}
        if "max_vram_mb" in textures:
            cfg.max_vram_mb = float(textures["max_vram_mb"])

        dups = raw.get("duplicates", {})
        if "check_exact" in dups:
            cfg.check_exact_duplicates = bool(dups["check_exact"])
        if "check_case_collisions" in dups:
            cfg.check_case_collisions = bool(dups["check_case_collisions"])
        if "min_size_bytes" in dups:
            cfg.min_duplicate_bytes = int(dups["min_size_bytes"])

    if preset_override:
        apply_preset(cfg, preset_override)

    cfg.ignore_dirs.update({"_ReviewRequired", "Отчёты"})
    return cfg
