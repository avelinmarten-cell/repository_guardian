"""Упрощённый лаунчер TuderDev Asset Guard: авто-исправление имён, _ReviewRequired, отчёты и автослежение."""

from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from asset_guard.cli import _configure_stdio, main
from asset_guard.reporter import (
    _c,
    _elven_header_lines,
    _enable_windows_ansi,
    next_report_pair,
)
from asset_guard.scanner import REPORTS_DIR_NAME


def _pick_folder_dialog() -> Path | None:
    """Открывает стандартное окно Windows для выбора папки мышкой."""
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        root.lift()
        root.focus_force()
        root.update()
        selected = filedialog.askdirectory(
            parent=root,
            title="Выберите папку для проверки",
        )
        root.destroy()
        return Path(selected) if selected else None
    except Exception:
        return None


def _ask_folder_path(default_dir: Path) -> Path | None:
    print("\nОткрываю окно выбора папки...")
    picked = _pick_folder_dialog()
    if picked is not None:
        return picked
    try:
        raw = input("Или вставь путь вручную (Enter = отмена): ").lstrip("\ufeff").strip().strip('"')
    except (EOFError, KeyboardInterrupt):
        return None
    return Path(raw) if raw else None


def _run_drag_and_drop(raw_args: list[str]) -> int:
    """При перетаскивании на ЗАПУСК.bat сразу чинит имена и убирает проблемные в _ReviewRequired."""
    paths = [Path(arg.strip('"')) for arg in raw_args if arg.strip()]
    if not paths:
        return 0
    if len(paths) == 1 and paths[0].is_dir():
        return main([str(paths[0]), "--fix-names", "--clean", "--color"])

    existing = [p for p in paths if p.exists()]
    if existing:
        parents = [str(p.resolve() if p.is_dir() else p.resolve().parent) for p in existing]
        common = Path(os.path.commonpath(parents))
        return main([str(common), "--files", *[str(p) for p in existing], "--fix-names", "--clean", "--color"])

    return main([str(paths[0]), "--fix-names", "--clean", "--color"])


def _print_menu(color: bool) -> None:
    print()
    for line in _elven_header_lines(color):
        print(line)
    print(f"  {_c('►', '1;33', color)} {_c('Порядок в ассетах: имена, текстуры и _ReviewRequired', '1;32', color)}")
    print()
    items = (
        ("[1]", "Проверить и исправить ДЕМО-ПРОЕКТ (имена + _ReviewRequired)"),
        ("[2]", "Проверить и исправить СВОЮ ПАПКУ (выбрать мышкой)"),
        ("[3]", "Включить Зоркий Дозор — автослежение (--watch)"),
        ("[4]", "Сохранить отчёт в «Отчёты» (Отчёт_1, Отчёт_2...)"),
        ("[5]", "Восстановить демо-проект (demo_game_repo)"),
        ("[6]", "Проверить код автотестами"),
        ("[0]", "Выход (или q / exit)"),
    )
    for num, label in items:
        print(f"   {_c(num, '1;33', color)} {label}")
    print()


def interactive_menu() -> int:
    _configure_stdio()
    _enable_windows_ansi()
    demo_dir = _ROOT / "demo_game_repo"
    color = True
    exit_words = {"0", "q", "quit", "exit", "выход"}

    while True:
        _print_menu(color)
        try:
            choice = input("Выбери цифру и нажми Enter [1]: ").lstrip("\ufeff").strip().lower() or "1"
        except (EOFError, KeyboardInterrupt):
            print("\nВыход.")
            return 0
        print()

        if choice in exit_words:
            print("Пусть свет Эльдара хранит ваш код! До встречи!")
            return 0
        elif choice == "1":
            main([str(demo_dir), "--fix-names", "--clean", "--color"])
        elif choice == "2":
            target = _ask_folder_path(demo_dir)
            if target is not None:
                main([str(target), "--fix-names", "--clean", "--color"])
            else:
                print("Выбор папки отменён.")
        elif choice == "3":
            target = _ask_folder_path(demo_dir)
            if target is not None:
                main([str(target), "--watch", "--color"])
                continue
            else:
                print("Выбор папки отменён.")
        elif choice == "4":
            target: Path | None = demo_dir
            try:
                sub = input("Папка для отчёта (Enter = демо-проект, 2 = выбрать свою): ").lstrip("\ufeff").strip()
            except (EOFError, KeyboardInterrupt):
                sub = ""
            if sub == "2":
                target = _ask_folder_path(demo_dir)
                if target is None:
                    print("Выбор папки отменён.")
            if target is not None:
                reports_dir = _ROOT / REPORTS_DIR_NAME
                md_out, json_out = next_report_pair(reports_dir)
                main([str(target), "--markdown", str(md_out), "--json", str(json_out), "--color"])
                print(f"\nОтчёты сохранены в папку «{REPORTS_DIR_NAME}»:")
                print(f"  - {md_out}")
                print(f"  - {json_out}")
        elif choice == "5":
            from create_demo_repo import build_demo_repo

            build_demo_repo(demo_dir)
            print(f"Демо-проект восстановлен: {demo_dir}")
        elif choice == "6":
            suite = unittest.defaultTestLoader.discover(str(_ROOT / "tests"), pattern="test_*.py")
            unittest.TextTestRunner(verbosity=2).run(suite)
        else:
            print("Введи цифру от 0 до 6.")

        try:
            after = input("\nНажми Enter для меню (или 0 / q для выхода): ").lstrip("\ufeff").strip().lower()
            if after in exit_words:
                print("Пусть свет Эльдара хранит ваш код! До встречи!")
                return 0
        except (EOFError, KeyboardInterrupt):
            return 0


if __name__ == "__main__":
    _configure_stdio()
    _enable_windows_ansi()
    if len(sys.argv) > 1:
        raise SystemExit(_run_drag_and_drop(sys.argv[1:]))
    raise SystemExit(interactive_menu())
