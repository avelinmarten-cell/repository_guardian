"""Сканер репозитория: сбор путей, проверки, авто-переименование и очистка."""

from __future__ import annotations

import os
import shutil
import time
import uuid
from pathlib import Path

from .checks import (
    check_directory,
    check_filename,
    check_forbidden,
    check_weight_and_texture,
    classify_asset,
    find_duplicates,
    suggest_clean_name,
)
from .models import AssetIssue, FileEntry, IssueType, RulesConfig, ScanReport

REVIEW_DIR_NAME = "_ReviewRequired"
REPORTS_DIR_NAME = "Отчёты"


def _is_ignored_dir(name: str, config: RulesConfig) -> bool:
    return name in {REVIEW_DIR_NAME, REPORTS_DIR_NAME} or name in config.ignore_dirs


def _should_skip_file(rel_path: Path, config: RulesConfig) -> bool:
    if any(_is_ignored_dir(part, config) for part in rel_path.parts[:-1]):
        return True
    ext = rel_path.suffix.lower()
    if ext in config.ignore_extensions:
        return True
    return False


def _safe_rel(abs_path: Path, root_resolved: Path) -> Path:
    try:
        return abs_path.relative_to(root_resolved)
    except ValueError:
        return Path(abs_path.name)


def _is_same_file(a: Path, b: Path) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:
        return False


def _unique_destination(dest: Path, src: Path | None = None) -> Path:
    if not dest.exists() or (src is not None and _is_same_file(src, dest)):
        return dest
    counter = 1
    while True:
        candidate = dest.with_name(f"{dest.stem}_{counter}{dest.suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


def collect_from_dir(
    root: Path,
    config: RulesConfig,
) -> tuple[list[FileEntry], list[tuple[Path, bool]]]:
    """Рекурсивно собирает файлы и подпапки в директории с учётом исключений."""
    entries: list[FileEntry] = []
    dirs: list[tuple[Path, bool]] = []
    root_resolved = root.resolve()

    for dirpath, dirnames, filenames in os.walk(root_resolved):
        raw_has_subdirs = bool(dirnames)
        dirnames[:] = sorted(d for d in dirnames if not _is_ignored_dir(d, config))
        current_dir = Path(dirpath)

        if current_dir != root_resolved:
            rel_dir = current_dir.relative_to(root_resolved)
            is_empty = not raw_has_subdirs and not filenames
            dirs.append((rel_dir, is_empty))

        for fname in sorted(filenames):
            abs_path = current_dir / fname
            rel_path = abs_path.relative_to(root_resolved)
            if _should_skip_file(rel_path, config):
                continue
            try:
                size = abs_path.stat().st_size
            except OSError:
                continue
            entries.append(
                FileEntry(
                    abs_path=abs_path,
                    rel_path=rel_path,
                    size_bytes=size,
                    category=classify_asset(abs_path),
                )
            )
    return entries, dirs


def collect_entries_from_dir(root: Path, config: RulesConfig) -> list[FileEntry]:
    """Совместимая обёртка: возвращает только список файлов из директории."""
    entries, _ = collect_from_dir(root, config)
    return entries


def collect_from_paths(
    paths: list[Path],
    root: Path,
    config: RulesConfig,
) -> tuple[list[FileEntry], list[tuple[Path, bool]]]:
    """Собирает файлы и подпапки из списка путей (поддерживает и файлы, и папки)."""
    entries: list[FileEntry] = []
    dirs: list[tuple[Path, bool]] = []
    root_resolved = root.resolve()
    seen_files: set[Path] = set()
    seen_dirs: set[Path] = set()

    for raw_path in paths:
        candidate = raw_path if raw_path.is_absolute() else (root_resolved / raw_path)
        abs_path = candidate.resolve()

        if abs_path.is_dir():
            if _is_ignored_dir(abs_path.name, config):
                continue
            if abs_path != root_resolved and abs_path not in seen_dirs:
                seen_dirs.add(abs_path)
                rel_dir = _safe_rel(abs_path, root_resolved)
                try:
                    is_empty = not any(abs_path.iterdir())
                except OSError:
                    is_empty = False
                dirs.append((rel_dir, is_empty))

            sub_entries, sub_dirs = collect_from_dir(abs_path, config)
            for s_rel_dir, s_empty in sub_dirs:
                s_abs = (abs_path / s_rel_dir).resolve()
                if s_abs not in seen_dirs:
                    seen_dirs.add(s_abs)
                    try:
                        mapped_dir = s_abs.relative_to(root_resolved)
                    except ValueError:
                        mapped_dir = Path(abs_path.name) / s_rel_dir
                    dirs.append((mapped_dir, s_empty))

            for entry in sub_entries:
                if entry.abs_path in seen_files:
                    continue
                seen_files.add(entry.abs_path)
                try:
                    mapped_file = entry.abs_path.relative_to(root_resolved)
                except ValueError:
                    mapped_file = Path(abs_path.name) / entry.rel_path
                entries.append(
                    FileEntry(
                        abs_path=entry.abs_path,
                        rel_path=mapped_file,
                        size_bytes=entry.size_bytes,
                        category=entry.category,
                    )
                )
            continue

        if abs_path in seen_files or not abs_path.is_file():
            continue
        seen_files.add(abs_path)

        rel_path = _safe_rel(abs_path, root_resolved)
        if _should_skip_file(rel_path, config):
            continue

        try:
            size = abs_path.stat().st_size
        except OSError:
            continue

        entries.append(
            FileEntry(
                abs_path=abs_path,
                rel_path=rel_path,
                size_bytes=size,
                category=classify_asset(abs_path),
            )
        )

    return entries, dirs


def collect_entries_from_paths(
    paths: list[Path],
    root: Path,
    config: RulesConfig,
) -> list[FileEntry]:
    """Совместимая обёртка: возвращает только FileEntry из списка путей."""
    entries, _ = collect_from_paths(paths, root, config)
    return entries


def _safe_rename_file(src: Path, dest: Path) -> None:
    """Безопасно переименовывает файл (включая смену регистра на Windows NTFS)."""
    if _is_same_file(src, dest):
        tmp = src.with_name(f".__ag_tmp_{uuid.uuid4().hex}{src.suffix}")
        src.rename(tmp)
        tmp.rename(dest)
    else:
        src.rename(dest)


def fix_invalid_filenames(
    root_resolved: Path,
    entries: list[FileEntry],
    config: RulesConfig,
) -> list[tuple[Path, Path]]:
    """Автоматически переименовывает файлы с неверными именами в корректные."""
    renamed: list[tuple[Path, Path]] = []

    for entry in entries:
        if check_forbidden(entry, config):
            continue
        if not check_filename(entry, config):
            continue

        clean_name = suggest_clean_name(entry.rel_path, config, entry.category)
        src = entry.abs_path
        dest = _unique_destination(src.with_name(clean_name), src=src)
        if src.name == dest.name:
            continue

        try:
            _safe_rename_file(src, dest)
            # Переименовываем .meta-файл Unity, если он есть рядом
            src_meta = src.with_name(src.name + ".meta")
            if src_meta.is_file():
                _safe_rename_file(src_meta, dest.with_name(dest.name + ".meta"))
        except OSError:
            continue

        old_rel = entry.rel_path
        new_rel = entry.rel_path.with_name(dest.name)
        entry.abs_path = dest
        entry.rel_path = new_rel
        renamed.append((old_rel, new_rel))

    return renamed


def move_problematic_files(
    root_resolved: Path,
    entries: list[FileEntry],
    issues: list[AssetIssue],
) -> list[tuple[Path, Path]]:
    """Перемещает все проблемные файлы в папку _ReviewRequired с сохранением структуры."""
    by_rel = {entry.rel_path: entry.abs_path for entry in entries}
    seen_rels: set[Path] = set()
    to_move: list[Path] = []
    for issue in issues:
        if issue.details.get("is_dir"):
            continue
        if issue.path not in seen_rels:
            seen_rels.add(issue.path)
            to_move.append(issue.path)

    if not to_move:
        return []

    review_root = root_resolved / REVIEW_DIR_NAME
    moved: list[tuple[Path, Path]] = []

    for rel_path in to_move:
        src = by_rel.get(rel_path)
        if src is None or not src.is_file():
            continue
        dest = _unique_destination(review_root / rel_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dest))
        moved.append((rel_path, dest.relative_to(root_resolved)))

    return moved


def run_scan(
    root: Path,
    config: RulesConfig,
    explicit_paths: list[Path] | None = None,
    check_pixel_dups: bool = False,
    clean: bool = False,
    fix_names: bool = False,
) -> ScanReport:
    """Выполняет цикл проверки: при fix_names=True чинит имена, при clean=True переносит проблемные в _ReviewRequired."""
    started = time.perf_counter()
    root_resolved = root.resolve()

    if explicit_paths is not None:
        entries, dirs = collect_from_paths(explicit_paths, root_resolved, config)
    else:
        entries, dirs = collect_from_dir(root_resolved, config)

    renamed_files: list[tuple[Path, Path]] = []
    if fix_names:
        renamed_files = fix_invalid_filenames(root_resolved, entries, config)

    issues = []
    for rel_dir, is_empty in dirs:
        issues.extend(check_directory(rel_dir, config, is_empty=is_empty))

    for entry in entries:
        forbidden = check_forbidden(entry, config)
        if forbidden:
            issues.extend(forbidden)
            continue
        issues.extend(check_filename(entry, config))
        issues.extend(check_weight_and_texture(entry, config))

    dup_issues, wasted_bytes = find_duplicates(entries, config, check_pixel_dups=check_pixel_dups)
    issues.extend(dup_issues)

    # Сортируем отчёт по пути и серьёзности
    issues.sort(key=lambda item: (item.path.as_posix().lower(), item.severity.value, item.issue_type.value))

    moved_files: list[tuple[Path, Path]] = []
    if clean:
        moved_files = move_problematic_files(root_resolved, entries, issues)

    elapsed = time.perf_counter() - started
    total_bytes = sum(e.size_bytes for e in entries)

    return ScanReport(
        root=root_resolved,
        total_files=len(entries),
        total_bytes=total_bytes,
        elapsed_seconds=elapsed,
        issues=issues,
        duplicate_wasted_bytes=wasted_bytes,
        total_dirs=len(dirs),
        moved_files=moved_files,
        renamed_files=renamed_files,
    )
