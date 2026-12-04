"""Точка входа CLI-программы TuderDev Asset Guard."""

from __future__ import annotations

import argparse
import os
import stat
import sys
import threading
import time
from datetime import datetime
from pathlib import Path

if __package__ in (None, ""):
    _pkg_parent = str(Path(__file__).resolve().parent.parent)
    if _pkg_parent not in sys.path:
        sys.path.insert(0, _pkg_parent)

from asset_guard.config import DEFAULT_CONFIG_TEMPLATE, load_config
from asset_guard.reporter import (
    next_report_pair,
    render_console_report,
    write_json_report,
    write_markdown_report,
)
from asset_guard.scanner import REPORTS_DIR_NAME, collect_entries_from_dir, run_scan

PRE_COMMIT_HOOK = """#!/usr/bin/env sh
# TuderDev Asset Guard pre-commit hook
FILES=$(git diff --cached --name-only --diff-filter=ACM)
if [ -z "$FILES" ]; then
    exit 0
fi
printf "%s\\n" "$FILES" | python -m asset_guard . --stdin
"""


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="asset-guard",
        description=(
            "Лёгкая локальная CLI-утилита для проверки репозитория проекта: "
            "имена файлов, дубликаты и тяжёлые ассеты/текстуры."
        ),
    )
    parser.add_argument(
        "target",
        nargs="?",
        default=".",
        help="Путь к корню репозитория или папке ассетов (по умолчанию: текущая папка)",
    )
    parser.add_argument(
        "--files",
        nargs="+",
        type=Path,
        default=None,
        help="Явный список путей к файлам для проверки",
    )
    parser.add_argument(
        "--paths-file",
        type=Path,
        default=None,
        help="Текстовый файл со списком путей к файлам (по одному пути на строку)",
    )
    parser.add_argument(
        "--stdin",
        action="store_true",
        help="Читать список путей к файлам из стандартного ввода (stdin)",
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Путь к TOML-файлу правил (по умолчанию ищется .assetguard.toml в корне)",
    )
    parser.add_argument(
        "--preset",
        choices=["default", "unity", "unreal"],
        default=None,
        help="Применить встроенный пресет правил под движок",
    )
    parser.add_argument(
        "--pixel-dups",
        action="store_true",
        help="Дополнительно искать дубликаты текстур по декодированным пикселям (нужен Pillow)",
    )
    parser.add_argument(
        "--json",
        dest="json_out",
        type=Path,
        default=None,
        help="Сохранить отчёт в JSON-файл",
    )
    parser.add_argument(
        "--markdown",
        dest="md_out",
        type=Path,
        default=None,
        help="Сохранить отчёт в Markdown-файл",
    )
    parser.add_argument(
        "--init",
        action="store_true",
        help="Создать шаблонный конфиг .assetguard.toml в целевой папке и выйти",
    )
    parser.add_argument(
        "--install-hook",
        action="store_true",
        help="Установить Git pre-commit hook в .git/hooks/pre-commit и выйти",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Возвращать код возврата 1 даже при наличии только WARNING",
    )
    parser.add_argument(
        "--theme",
        choices=["holiday", "classic"],
        default="holiday",
        help="Оформление вывода в консоль: holiday (новогоднее, по умолчанию) или classic",
    )
    parser.add_argument(
        "--color",
        action="store_true",
        help="Принудительно включить ANSI-цвета в консоли",
    )
    parser.add_argument(
        "--fix-names",
        action="store_true",
        help="Автоматически переименовывать файлы с неправильными именами в корректные",
    )
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Автоматически переместить все проблемные файлы в папку _ReviewRequired для ручной проверки",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="Автослежение: автоматически перепроверять папку при добавлении или изменении файлов",
    )
    parser.add_argument(
        "--auto-report",
        action="store_true",
        help="Автоматически сохранить отчёты в папку Отчёты (Отчёт_1.md/.json, Отчёт_2.md/.json...)",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=1.5,
        help="Интервал проверки в режиме --watch (по умолчанию: 1.5 сек)",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="Отключить ANSI-цвета в консоли",
    )
    return parser


def _read_paths_from_file(path: Path) -> list[Path]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [Path(line.strip()) for line in lines if line.strip() and not line.strip().startswith("#")]


def _install_git_hook(root: Path) -> int:
    hooks_dir = root / ".git" / "hooks"
    if not hooks_dir.is_dir():
        print(f"Ошибка: не найдена папка {hooks_dir}. Сначала инициализируйте Git-репозиторий.", file=sys.stderr)
        return 2
    hook_file = hooks_dir / "pre-commit"
    hook_file.write_text(PRE_COMMIT_HOOK, encoding="utf-8", newline="\n")
    try:
        current_mode = hook_file.stat().st_mode
        hook_file.chmod(current_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass
    print(f"Pre-commit хук установлен: {hook_file}")
    return 0


def _save_scan_reports(report, root: Path, args: argparse.Namespace) -> None:
    """Сохраняет JSON/Markdown отчёты (по явным путям и/или с автонумерацией в Отчёты/)."""
    md_out: Path | None = args.md_out
    json_out: Path | None = args.json_out
    if getattr(args, "auto_report", False):
        auto_md, auto_json = next_report_pair(root / REPORTS_DIR_NAME)
        md_out = md_out or auto_md
        json_out = json_out or auto_json

    if json_out:
        write_json_report(report, json_out)
    if md_out:
        write_markdown_report(report, md_out)
    if getattr(args, "auto_report", False):
        print(f"\nОтчёты сохранены:\n  - {md_out}\n  - {json_out}")


def _snapshot_dir(root: Path, config) -> dict[str, tuple[int, int]]:
    """Снимок состояния файлов (путь -> (размер, mtime_ns)) для режима автослежения."""
    snap: dict[str, tuple[int, int]] = {}
    for entry in collect_entries_from_dir(root, config):
        try:
            st = entry.abs_path.stat()
            snap[entry.rel_path.as_posix()] = (st.st_size, st.st_mtime_ns)
        except OSError:
            continue
    return snap


def _watch_loop(
    args: argparse.Namespace,
    root: Path,
    stop_event: threading.Event | None = None,
) -> int:
    """Автоматически запускает проверку каждый раз, когда в папке меняются файлы."""
    print(f"[Режим автослежения] Папка: {root.resolve()}")
    print(
        "Добавляйте, переименовывайте или меняйте файлы — проверка запустится сама.\n"
        "Для остановки и выхода нажмите Enter (или введите q + Enter), либо Ctrl+C.\n"
    )

    if stop_event is None:
        stop_event = threading.Event()

    use_msvcrt = os.name == "nt" and bool(sys.stdin) and sys.stdin.isatty()
    if not use_msvcrt and not stop_event.is_set():
        def _stdin_watcher() -> None:
            try:
                while not stop_event.is_set():
                    line = sys.stdin.readline()
                    if line == "":
                        return
                    if line.strip().lower() in ("", "q", "quit", "exit", "0", "выход"):
                        stop_event.set()
                        return
            except Exception:
                return

        threading.Thread(target=_stdin_watcher, daemon=True).start()

    prev_snap: dict[str, tuple[int, int]] | None = None
    interval = max(0.3, args.interval)
    try:
        while not stop_event.is_set():
            config = load_config(root, config_path=args.config, preset_override=args.preset)
            curr_snap = _snapshot_dir(root, config)
            if prev_snap is None or curr_snap != prev_snap:
                if prev_snap is not None:
                    now = datetime.now().strftime("%H:%M:%S")
                    print(f"\n[{now}] Обнаружены изменения — запускаю автопроверку...\n")
                report = run_scan(
                    root=root,
                    config=config,
                    explicit_paths=None,
                    check_pixel_dups=args.pixel_dups,
                    clean=args.clean,
                    fix_names=args.fix_names,
                )
                print(
                    render_console_report(
                        report,
                        no_color=args.no_color,
                        force_color=args.color,
                        theme=args.theme,
                    )
                )
                _save_scan_reports(report, root, args)
                prev_snap = curr_snap
                print("\n[Автослежение активно — нажмите Enter (или q + Enter) для выхода в меню]", flush=True)

            if use_msvcrt:
                import msvcrt

                deadline = time.monotonic() + interval
                while time.monotonic() < deadline and not stop_event.is_set():
                    if msvcrt.kbhit():
                        ch = msvcrt.getwch()
                        if ch in ("\r", "\n", "\x1b", "q", "Q", "й", "Й", "0"):
                            stop_event.set()
                            break
                    time.sleep(0.1)
            else:
                stop_event.wait(interval)
    except KeyboardInterrupt:
        pass
    print("\n[Режим автослежения] Остановлено.")
    return 0


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = build_parser()
    args = parser.parse_args(argv)
    root = Path(args.target)

    if args.init:
        root.mkdir(parents=True, exist_ok=True)
        cfg_file = root / ".assetguard.toml"
        if cfg_file.exists():
            print(f"Конфиг уже существует: {cfg_file}", file=sys.stderr)
            return 2
        cfg_file.write_text(DEFAULT_CONFIG_TEMPLATE, encoding="utf-8")
        print(f"Создан файл конфигурации: {cfg_file}")
        return 0

    if args.install_hook:
        return _install_git_hook(root)

    if not root.exists():
        print(f"Ошибка: путь '{root}' не существует.", file=sys.stderr)
        return 2

    explicit_paths: list[Path] | None = None
    if root.is_file() and not (args.files or args.paths_file or args.stdin):
        explicit_paths = [root]
        root = root.parent
    elif args.files or args.paths_file or args.stdin:
        explicit_paths = []
        if args.files:
            explicit_paths.extend(args.files)
        if args.paths_file:
            if not args.paths_file.is_file():
                print(f"Ошибка: файл списка путей '{args.paths_file}' не найден.", file=sys.stderr)
                return 2
            explicit_paths.extend(_read_paths_from_file(args.paths_file))
        if args.stdin:
            explicit_paths.extend(
                Path(line.strip()) for line in sys.stdin.read().splitlines() if line.strip()
            )

    if args.watch:
        return _watch_loop(args, root)

    config = load_config(root, config_path=args.config, preset_override=args.preset)
    report = run_scan(
        root=root,
        config=config,
        explicit_paths=explicit_paths,
        check_pixel_dups=args.pixel_dups,
        clean=args.clean,
        fix_names=args.fix_names,
    )

    print(
        render_console_report(
            report,
            no_color=args.no_color,
            force_color=args.color,
            theme=args.theme,
        )
    )

    _save_scan_reports(report, root, args)

    if report.error_count > 0:
        return 1
    if args.strict and report.warning_count > 0:
        return 1
    return 0


def run_entrypoint() -> int:
    """Точка запуска для guard.py / cli.py / __main__.py с поддержкой запуска без аргументов в VS Code."""
    argv: list[str] | None = None
    if len(sys.argv) == 1:
        demo_dir = Path(__file__).resolve().parent.parent / "demo_game_repo"
        if demo_dir.is_dir():
            _configure_stdio()
            print(f"[Автовыбор] Путь не указан — проверяю демо-репозиторий: {demo_dir}\n")
            argv = [str(demo_dir)]

    code = main(argv)
    if code != 0 and "debugpy" in sys.modules:
        print(f"\n[Отладка VS Code] Завершено с кодом проверки {code} (найдены нарушения в ассетах).")
        return 0
    return code


if __name__ == "__main__":
    raise SystemExit(run_entrypoint())
