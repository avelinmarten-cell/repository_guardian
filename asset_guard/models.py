"""Модели данных для отчёта и конфигурации."""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

_DC_KW = {"slots": True} if sys.version_info >= (3, 10) else {}


class IssueType(str, Enum):
    INVALID_NAME = "Неверное имя"
    TOO_HEAVY = "Слишком большой вес"
    DUPLICATE = "Дубликат"
    FORBIDDEN_FILE = "Запрещённый файл"


class Severity(str, Enum):
    ERROR = "ERROR"
    WARNING = "WARNING"


@dataclass(**_DC_KW)
class AssetIssue:
    path: Path
    issue_type: IssueType
    severity: Severity
    message: str
    suggestion: str = ""
    details: dict[str, str | int | float] = field(default_factory=dict)


@dataclass(**_DC_KW)
class TextureInfo:
    width: int
    height: int
    format_name: str
    channels: int = 4

    @property
    def is_power_of_two(self) -> bool:
        return (
            self.width > 0
            and self.height > 0
            and (self.width & (self.width - 1)) == 0
            and (self.height & (self.height - 1)) == 0
        )

    @property
    def estimated_vram_mb(self) -> float:
        # Оценка несжатого RGBA в VRAM + ~33% на mipmap-цепочку
        raw_bytes = self.width * self.height * self.channels * 1.33
        return raw_bytes / (1024 * 1024)


@dataclass(**_DC_KW)
class FileEntry:
    abs_path: Path
    rel_path: Path
    size_bytes: int
    category: str


@dataclass(**_DC_KW)
class RulesConfig:
    preset: str = "default"
    ignore_dirs: set[str] = field(default_factory=lambda: {
        ".git", ".svn", ".hg", ".vs", ".idea", ".vscode", "__pycache__",
        "node_modules", "Library", "Temp", "Obj", "Build", "Builds", "Logs",
        "Intermediate", "Saved", "DerivedDataCache", "Binaries", "_ReviewRequired", "Отчёты",
    })
    ignore_extensions: set[str] = field(default_factory=lambda: {
        ".meta", ".pyc", ".log", ".tmp", ".lock",
    })
    forbidden_extensions: set[str] = field(default_factory=lambda: {
        ".psd", ".blend1", ".bak", ".swp", ".ds_store", ".db",
    })

    # Naming
    naming_style: str = "snake_case"
    allow_cyrillic: bool = False
    allow_spaces: bool = False
    max_name_length: int = 64
    banned_words: list[str] = field(default_factory=lambda: [
        "final", "new", "copy", "temp", "tmp", "test", "draft", "backup",
        "old", "untitled", "финал", "финальный", "финальная", "новый", "новая",
        "копия", "тест", "безымянный",
    ])
    ignore_filenames: set[str] = field(default_factory=lambda: {
        "README.md", "LICENSE", ".gitignore", ".gitattributes", ".assetguard.toml",
        "__init__.py", "__main__.py",
    })
    custom_regex: str = ""
    prefixes_enabled: bool = False
    category_prefixes: dict[str, list[str]] = field(default_factory=dict)

    # Weights (MB)
    default_max_mb: float = 15.0
    texture_max_mb: float = 5.0
    audio_max_mb: float = 10.0
    model_max_mb: float = 20.0
    video_max_mb: float = 50.0

    # Textures
    max_texture_width: int = 2048
    max_texture_height: int = 2048
    require_power_of_two: bool = True
    npot_exempt_dirs: set[str] = field(default_factory=lambda: {
        "ui", "icons", "fonts", "screenshots",
    })
    max_vram_mb: float = 32.0

    # Duplicates
    check_exact_duplicates: bool = True
    check_case_collisions: bool = True
    min_duplicate_bytes: int = 1


@dataclass(**_DC_KW)
class ScanReport:
    root: Path
    total_files: int
    total_bytes: int
    elapsed_seconds: float
    issues: list[AssetIssue] = field(default_factory=list)
    duplicate_wasted_bytes: int = 0
    total_dirs: int = 0
    moved_files: list[tuple[Path, Path]] = field(default_factory=list)
    renamed_files: list[tuple[Path, Path]] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return sum(1 for item in self.issues if item.severity == Severity.ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for item in self.issues if item.severity == Severity.WARNING)

    @property
    def problematic_files_count(self) -> int:
        return len({item.path for item in self.issues})
