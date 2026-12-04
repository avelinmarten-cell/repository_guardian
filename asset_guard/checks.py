"""Логика всех проверок: имена, запрещённые файлы, вес/текстуры и дубликаты."""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from pathlib import Path

from .image_probe import compute_pixel_hash, probe_texture
from .models import AssetIssue, FileEntry, IssueType, RulesConfig, Severity

TEXTURE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tga", ".bmp", ".webp", ".dds", ".tif", ".tiff", ".gif", ".exr", ".hdr"}
AUDIO_EXTENSIONS = {".wav", ".ogg", ".mp3", ".flac", ".aiff", ".m4a"}
MODEL_EXTENSIONS = {".fbx", ".obj", ".gltf", ".glb", ".blend", ".dae", ".3ds"}
VIDEO_EXTENSIONS = {".mp4", ".mov", ".webm", ".avi", ".mkv"}
CODE_EXTENSIONS = {".cs", ".py", ".cpp", ".h", ".hpp", ".gd", ".shader", ".hlsl", ".glsl"}

CYRILLIC_RE = re.compile(r"[а-яА-ЯёЁ]")
COPY_NUMBER_RE = re.compile(r"(?:\(\d+\)|_v\d+$|-\d+$)", re.IGNORECASE)
SNAKE_CASE_RE = re.compile(r"^[a-z0-9]+(?:_[a-z0-9]+)*$")
PASCAL_CASE_RE = re.compile(r"^(?:[A-Z]{1,4}_)?[A-Z][a-zA-Z0-9]*(?:_[A-Z0-9][a-zA-Z0-9]*)*$")
KEBAB_CASE_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
VALID_DIR_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]*$")

_CYR_TO_LAT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch", "ъ": "",
    "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
}


def classify_asset(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in TEXTURE_EXTENSIONS:
        return "texture"
    if ext in AUDIO_EXTENSIONS:
        return "audio"
    if ext in MODEL_EXTENSIONS:
        return "model"
    if ext in VIDEO_EXTENSIONS:
        return "video"
    if ext in CODE_EXTENSIONS:
        return "code"
    return "other"


def suggest_clean_name(
    path: Path,
    config: RulesConfig,
    category: str,
    is_dir: bool = False,
) -> str:
    """Генерирует подсказку корректного имени файла или папки без слов-паразитов и кириллицы."""
    stem = path.name.lower() if is_dir else path.stem.lower()
    ext = "" if is_dir else path.suffix.lower()

    raw_tokens = [tok for tok in re.split(r"[^a-zа-яё0-9]+", stem) if tok]
    banned = set(config.banned_words)
    clean_raw = [
        "".join(_CYR_TO_LAT.get(ch, ch) for ch in tok)
        for tok in raw_tokens
        if tok not in banned and not re.fullmatch(r"v\d+", tok)
    ]
    filtered = [tok for tok in clean_raw if tok]
    if not filtered:
        filtered = ["folder"] if is_dir else ["asset"]

    if config.naming_style == "pascal_case":
        body = "_".join(tok.capitalize() for tok in filtered)
        if config.prefixes_enabled and category in config.category_prefixes:
            prefixes = config.category_prefixes[category]
            matched = next((p for p in prefixes if body.upper().startswith(p.upper())), None)
            if matched:
                body = matched + body[len(matched):]
            elif prefixes:
                body = f"{prefixes[0]}{body}"
        return f"{body}{ext}"

    if config.naming_style == "kebab_case":
        return f"{'-'.join(filtered)}{ext}"

    return f"{'_'.join(filtered)}{ext}"


def check_forbidden(entry: FileEntry, config: RulesConfig) -> list[AssetIssue]:
    ext = entry.rel_path.suffix.lower()
    name_lower = entry.rel_path.name.lower()
    if ext in config.forbidden_extensions or name_lower in config.forbidden_extensions:
        return [
            AssetIssue(
                path=entry.rel_path,
                issue_type=IssueType.FORBIDDEN_FILE,
                severity=Severity.ERROR,
                message=f"Исходный или временный файл '{entry.rel_path.name}' не должен храниться в репозитории",
                suggestion="Удалите файл или добавьте его расширение в .gitignore",
            )
        ]
    return []


def check_filename(entry: FileEntry, config: RulesConfig) -> list[AssetIssue]:
    """Проверяет имя файла по регламенту: символы, стоп-слова, стиль и префиксы."""
    name = entry.rel_path.name
    if name in config.ignore_filenames:
        return []

    stem = entry.rel_path.stem
    issues: list[AssetIssue] = []
    reasons: list[str] = []

    if not config.allow_cyrillic and CYRILLIC_RE.search(name):
        reasons.append("содержит кириллицу")

    if not config.allow_spaces and " " in name:
        reasons.append("содержит пробелы")

    if len(name) > config.max_name_length:
        reasons.append(f"длиннее {config.max_name_length} символов ({len(name)})")

    if entry.rel_path.suffix != entry.rel_path.suffix.lower():
        reasons.append(f"расширение в верхнем регистре ({entry.rel_path.suffix})")

    # Стоп-слова ("final", "new", "copy", "(1)", "_v2")
    tokens = [tok.lower() for tok in re.split(r"[^a-zA-Zа-яА-ЯёЁ0-9]+", stem) if tok]
    found_banned = sorted({tok for tok in tokens if tok in config.banned_words})
    if found_banned:
        reasons.append(f"мусорные слова: {', '.join(found_banned)}")

    if COPY_NUMBER_RE.search(stem) or any(re.fullmatch(r"v\d+", tok) for tok in tokens):
        reasons.append("содержит суффикс ручного версионирования/копии")

    # Проверка стиля именования
    if entry.category == "code" and config.preset == "unity" and entry.rel_path.suffix.lower() == ".cs":
        if not PASCAL_CASE_RE.match(stem):
            reasons.append("C#-скрипт в Unity должен быть в PascalCase")
    elif config.naming_style == "snake_case" and not SNAKE_CASE_RE.match(stem):
        reasons.append("не соответствует snake_case (ожидаются строчные латинские буквы, цифры и '_')")
    elif config.naming_style == "pascal_case" and not PASCAL_CASE_RE.match(stem):
        reasons.append("не соответствует PascalCase")
    elif config.naming_style == "kebab_case" and not KEBAB_CASE_RE.match(stem):
        reasons.append("не соответствует kebab-case")

    if config.custom_regex:
        if not re.match(config.custom_regex, stem):
            reasons.append("не совпадает с пользовательским regex")

    if config.prefixes_enabled and entry.category in config.category_prefixes:
        allowed_prefixes = config.category_prefixes[entry.category]
        if allowed_prefixes and not any(stem.startswith(p) for p in allowed_prefixes):
            reasons.append(f"отсутствует обязательный префикс ({' / '.join(allowed_prefixes)})")

    if reasons:
        suggestion = suggest_clean_name(entry.rel_path, config, entry.category)
        issues.append(
            AssetIssue(
                path=entry.rel_path,
                issue_type=IssueType.INVALID_NAME,
                severity=Severity.ERROR,
                message="; ".join(reasons),
                suggestion=f"Переименуйте в: {suggestion}",
            )
        )

    return issues


def check_directory(
    rel_dir: Path,
    config: RulesConfig,
    is_empty: bool = False,
) -> list[AssetIssue]:
    """Проверяет имя папки на соответствие регламенту и предупреждает о пустых папках."""
    dir_name = rel_dir.name
    if not dir_name or dir_name in config.ignore_dirs:
        return []

    issues: list[AssetIssue] = []
    reasons: list[str] = []

    if not config.allow_cyrillic and CYRILLIC_RE.search(dir_name):
        reasons.append("содержит кириллицу")

    if not config.allow_spaces and " " in dir_name:
        reasons.append("содержит пробелы")

    if len(dir_name) > config.max_name_length:
        reasons.append(f"длиннее {config.max_name_length} символов ({len(dir_name)})")

    tokens = [tok.lower() for tok in re.split(r"[^a-zA-Zа-яА-ЯёЁ0-9]+", dir_name) if tok]
    found_banned = sorted({tok for tok in tokens if tok in config.banned_words})
    if found_banned:
        reasons.append(f"мусорные слова: {', '.join(found_banned)}")

    if COPY_NUMBER_RE.search(dir_name) or any(re.fullmatch(r"v\d+", tok) for tok in tokens):
        reasons.append("содержит суффикс ручного версионирования/копии")

    if not VALID_DIR_RE.match(dir_name) and not reasons:
        reasons.append("содержит недопустимые символы (допустимы латиница, цифры, '_' и '-')")

    if reasons:
        suggestion = suggest_clean_name(rel_dir, config, category="other", is_dir=True)
        issues.append(
            AssetIssue(
                path=rel_dir,
                issue_type=IssueType.INVALID_NAME,
                severity=Severity.ERROR,
                message="Папка: " + "; ".join(reasons),
                suggestion=f"Переименуйте папку в: {suggestion}",
                details={"is_dir": 1},
            )
        )

    if is_empty:
        issues.append(
            AssetIssue(
                path=rel_dir,
                issue_type=IssueType.INVALID_NAME,
                severity=Severity.WARNING,
                message="Пустая папка захламляет структуру репозитория",
                suggestion="Удалите пустую папку или добавьте в неё ассеты",
                details={"is_dir": 1},
            )
        )

    return issues


def check_weight_and_texture(entry: FileEntry, config: RulesConfig) -> list[AssetIssue]:
    """Проверяет вес файла в МБ, а для текстур — разрешение, PoT и оценку VRAM."""
    issues: list[AssetIssue] = []
    size_mb = entry.size_bytes / (1024 * 1024)

    limit_mb = {
        "texture": config.texture_max_mb,
        "audio": config.audio_max_mb,
        "model": config.model_max_mb,
        "video": config.video_max_mb,
    }.get(entry.category, config.default_max_mb)

    if size_mb > limit_mb:
        issues.append(
            AssetIssue(
                path=entry.rel_path,
                issue_type=IssueType.TOO_HEAVY,
                severity=Severity.ERROR,
                message=f"Вес файла {size_mb:.2f} МБ превышает лимит для '{entry.category}' ({limit_mb:.1f} МБ)",
                suggestion="Сожмите ассет (WebP/BC7/OGG/Draco) или уменьшите битрейт/разрешение",
                details={"size_mb": round(size_mb, 2), "limit_mb": limit_mb},
            )
        )

    if entry.category == "texture":
        tex = probe_texture(entry.abs_path)
        if tex is not None:
            if tex.width > config.max_texture_width or tex.height > config.max_texture_height:
                issues.append(
                    AssetIssue(
                        path=entry.rel_path,
                        issue_type=IssueType.TOO_HEAVY,
                        severity=Severity.ERROR,
                        message=(
                            f"Разрешение текстуры {tex.width}x{tex.height} ({tex.format_name}) "
                            f"превышает лимит {config.max_texture_width}x{config.max_texture_height} px "
                            f"(~{tex.estimated_vram_mb:.1f} МБ в VRAM)"
                        ),
                        suggestion=f"Уменьшите текстуру до {config.max_texture_width}px или ниже",
                        details={
                            "width": tex.width,
                            "height": tex.height,
                            "vram_mb": round(tex.estimated_vram_mb, 2),
                        },
                    )
                )
            elif tex.estimated_vram_mb > config.max_vram_mb:
                issues.append(
                    AssetIssue(
                        path=entry.rel_path,
                        issue_type=IssueType.TOO_HEAVY,
                        severity=Severity.WARNING,
                        message=(
                            f"Оценка потребления VRAM ~{tex.estimated_vram_mb:.1f} МБ "
                            f"(лимит {config.max_vram_mb:.1f} МБ при {tex.width}x{tex.height})"
                        ),
                        suggestion="Проверьте настройки сжатия текстуры (DXT/BC7/ASTC) в движке",
                    )
                )

            if config.require_power_of_two and not tex.is_power_of_two:
                parts_lower = {p.lower() for p in entry.rel_path.parent.parts}
                if not (parts_lower & config.npot_exempt_dirs):
                    issues.append(
                        AssetIssue(
                            path=entry.rel_path,
                            issue_type=IssueType.TOO_HEAVY,
                            severity=Severity.WARNING,
                            message=f"Размер текстуры {tex.width}x{tex.height} не является степенью двойки (NPOT)",
                            suggestion="Приведите стороны к 256/512/1024/2048 для корректных mipmap и GPU-сжатия",
                        )
                    )

    return issues


def _partial_hash(path: Path, chunk_size: int = 8192) -> str:
    hasher = hashlib.blake2b(digest_size=16)
    size = path.stat().st_size
    with path.open("rb") as fh:
        hasher.update(fh.read(chunk_size))
        if size > chunk_size * 2:
            fh.seek(-chunk_size, 2)
            hasher.update(fh.read(chunk_size))
    return hasher.hexdigest()


def _full_sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as fh:
        while block := fh.read(65536):
            hasher.update(block)
    return hasher.hexdigest()


def _duplicate_priority_key(entry: FileEntry, config: RulesConfig) -> tuple[bool, int, str]:
    """Сортирует дубликаты так, чтобы 'чистый' файл считался оригиналом, а копии/бэкапы — дубликатом."""
    path_tokens = {
        tok.lower()
        for tok in re.split(r"[^a-zA-Zа-яА-ЯёЁ0-9]+", entry.rel_path.with_suffix("").as_posix())
        if tok
    }
    looks_like_copy = bool(path_tokens & set(config.banned_words)) or bool(
        COPY_NUMBER_RE.search(entry.rel_path.stem)
    )
    return (looks_like_copy, len(entry.rel_path.parts), entry.rel_path.as_posix().lower())


def find_duplicates(
    entries: list[FileEntry],
    config: RulesConfig,
    check_pixel_dups: bool = False,
) -> tuple[list[AssetIssue], int]:
    """
    Быстрый 3-ступенчатый поиск дубликатов:
    1) Группировка по размеру в байтах
    2) Сравнение частичного хеша (начало и конец файла)
    3) Полный SHA-256
    Дополнительно: коллизии имён в разном регистре и дубликаты пикселей (через Pillow).
    """
    issues: list[AssetIssue] = []
    wasted_bytes = 0
    seen_pairs: set[tuple[Path, Path]] = set()

    if config.check_exact_duplicates:
        by_size: dict[int, list[FileEntry]] = defaultdict(list)
        for entry in entries:
            if entry.size_bytes >= config.min_duplicate_bytes:
                by_size[entry.size_bytes].append(entry)

        for size_bytes, group in by_size.items():
            if len(group) < 2:
                continue

            by_partial: dict[str, list[FileEntry]] = defaultdict(list)
            for item in group:
                try:
                    by_partial[_partial_hash(item.abs_path)].append(item)
                except OSError:
                    continue

            for p_group in by_partial.values():
                if len(p_group) < 2:
                    continue

                by_sha: dict[str, list[FileEntry]] = defaultdict(list)
                for item in p_group:
                    try:
                        by_sha[_full_sha256(item.abs_path)].append(item)
                    except OSError:
                        continue

                for dup_group in by_sha.values():
                    if len(dup_group) < 2:
                        continue
                    dup_group.sort(key=lambda e: _duplicate_priority_key(e, config))
                    original = dup_group[0]
                    size_kb = size_bytes / 1024
                    for dup in dup_group[1:]:
                        wasted_bytes += size_bytes
                        seen_pairs.add((original.rel_path, dup.rel_path))
                        issues.append(
                            AssetIssue(
                                path=dup.rel_path,
                                issue_type=IssueType.DUPLICATE,
                                severity=Severity.ERROR,
                                message=f"Точный дубликат файла '{original.rel_path.as_posix()}' ({size_kb:.1f} КБ, SHA-256)",
                                suggestion=f"Удалите дубликат и используйте ссылку на '{original.rel_path.as_posix()}'",
                                details={"original": original.rel_path.as_posix(), "wasted_bytes": size_bytes},
                            )
                        )

    if check_pixel_dups:
        by_pixels: dict[str, list[FileEntry]] = defaultdict(list)
        for entry in entries:
            if entry.category == "texture":
                px_hash = compute_pixel_hash(entry.abs_path)
                if px_hash:
                    by_pixels[px_hash].append(entry)

        for px_group in by_pixels.values():
            if len(px_group) < 2:
                continue
            px_group.sort(key=lambda e: _duplicate_priority_key(e, config))
            original = px_group[0]
            for dup in px_group[1:]:
                if (original.rel_path, dup.rel_path) in seen_pairs:
                    continue
                issues.append(
                    AssetIssue(
                        path=dup.rel_path,
                        issue_type=IssueType.DUPLICATE,
                        severity=Severity.WARNING,
                        message=(
                            f"Визуальный дубликат (одинаковые пиксели) с '{original.rel_path.as_posix()}', "
                            "но с другими метаданными/сжатием"
                        ),
                        suggestion="Оставьте один файл текстуры",
                    )
                )

    if config.check_case_collisions:
        by_lower_path: dict[str, list[FileEntry]] = defaultdict(list)
        for entry in entries:
            by_lower_path[entry.rel_path.as_posix().lower()].append(entry)
        for group in by_lower_path.values():
            if len(group) > 1:
                names = ", ".join(e.rel_path.as_posix() for e in group)
                for dup in group[1:]:
                    issues.append(
                        AssetIssue(
                            path=dup.rel_path,
                            issue_type=IssueType.DUPLICATE,
                            severity=Severity.WARNING,
                            message=f"Конфликт регистра путей ({names}) — сломает сборку на Linux/Android/macOS",
                            suggestion="Удалите один из файлов или приведите пути к нижнему регистру",
                        )
                    )

    return issues, wasted_bytes
