"""Форматирование отчётов в консоль (CLI), JSON и Markdown."""

from __future__ import annotations

import json
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

from .models import AssetIssue, IssueType, ScanReport, Severity


def _enable_windows_ansi() -> None:
    if os.name != "nt":
        return
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass


def _supports_color(no_color: bool, force_color: bool = False) -> bool:
    if no_color or os.environ.get("NO_COLOR"):
        return False
    if force_color or os.environ.get("FORCE_COLOR"):
        _enable_windows_ansi()
        return True
    # PyCharm Run Console и VS Code debugpy часто работают без TTY, но поддерживают ANSI-цвета
    if (
        os.environ.get("PYCHARM_HOSTED")
        or os.environ.get("TERM_PROGRAM") == "vscode"
        or "debugpy" in sys.modules
    ):
        _enable_windows_ansi()
        return True
    if not sys.stdout.isatty():
        return False
    _enable_windows_ansi()
    return True


def _c(text: str, code: str, enabled: bool) -> str:
    return f"\033[{code}m{text}\033[0m" if enabled else text


def _garland(length: int, color: bool) -> str:
    """Генерирует разноцветную новогоднюю гирлянду."""
    tokens = [
        ("❄", "1;36"),
        ("·", "34"),
        ("✦", "1;33"),
        ("·", "32"),
        ("●", "1;31"),
        ("·", "35"),
        ("❅", "1;36"),
        ("·", "33"),
        ("✦", "1;32"),
        ("·", "31"),
    ]
    parts = []
    for idx in range(length):
        sym, code = tokens[idx % len(tokens)]
        parts.append(_c(sym, code, color))
    return "".join(parts)


def _christmas_tree_lines(color: bool) -> list[str]:
    """Рисует аккуратную разноцветную мини-ёлочку ровно в 9 колонок шириной."""
    star = _c("★", "1;33", color)
    g = lambda s: _c(s, "1;32", color)  # noqa: E731
    r = lambda s: _c(s, "1;31", color)  # noqa: E731
    y = lambda s: _c(s, "1;33", color)  # noqa: E731
    b = lambda s: _c(s, "1;36", color)  # noqa: E731
    m = lambda s: _c(s, "1;35", color)  # noqa: E731
    trunk = _c("|_|", "33", color)

    bs = "\\"
    return [
        f"    {star}    ",
        f"   {g('/')}{r('●')}{g(bs)}   ",
        f"  {g('/')}{y('✦')}{g('*')}{b('●')}{g(bs)}  ",
        f" {g('/')}{m('●')}{g('*')}{y('★')}{g('*')}{r('●')}{g(bs)} ",
        f"   {trunk}   ",
    ]


def _issue_type_style(issue_type: IssueType) -> tuple[str, str]:
    """Возвращает (иконка, ANSI-код) для категории нарушения."""
    mapping = {
        IssueType.INVALID_NAME: ("✖", "1;31"),
        IssueType.TOO_HEAVY: ("▲", "1;33"),
        IssueType.DUPLICATE: ("❐", "1;35"),
        IssueType.FORBIDDEN_FILE: ("⊘", "1;31"),
    }
    return mapping.get(issue_type, ("•", "1;31"))


def _format_count(label: str, value: int, nonzero_code: str, color: bool) -> str:
    val_str = str(value)
    if value > 0:
        return f"{label}={_c(val_str, nonzero_code, color)}"
    return f"{label}={_c(val_str, '1;32', color)}"


def render_console_report(
    report: ScanReport,
    no_color: bool = False,
    force_color: bool = False,
    theme: str = "holiday",
) -> str:
    """Формирует яркий, читаемый CLI-отчёт со списком проблемных файлов и итоговой сводкой."""
    color = _supports_color(no_color, force_color=force_color)
    holiday = theme.lower() == "holiday"
    lines: list[str] = []

    root_str = str(report.root)
    title_badge = _c("  TUDERDEV ASSET GUARD  ", "1;44;97", color)
    subtitle = _c("Контроль имён, дубликатов и текстур ассетов", "36", color)

    if holiday:
        tree = _christmas_tree_lines(color)
        garland_top = _garland(43, color)
        garland_bot = _garland(43, color)
        snow_badge = _c("❄ С НАСТУПАЮЩИМ ❄", "1;36", color)

        lines.append(f"{tree[0]}   {_c('╭──', '36', color)} {garland_top} {_c('──╮', '36', color)}")
        lines.append(f"{tree[1]}   {_c('│', '36', color)} {title_badge}  {snow_badge}")
        lines.append(f"{tree[2]}   {_c('│', '36', color)} {subtitle}")
        lines.append(f"{tree[3]}   {_c('│', '36', color)} {_c('Путь:', '1;33', color)} {_c(root_str, '1', color)}")
        lines.append(f"{tree[4]}   {_c('╰──', '36', color)} {garland_bot} {_c('──╯', '36', color)}")
    else:
        box_width = max(68, min(96, len(root_str) + 28))
        top_border = "╭" + "─" * (box_width - 2) + "╮"
        bot_border = "╰" + "─" * (box_width - 2) + "╯"
        lines.append(_c(top_border, "34", color))
        lines.append(f"{_c('│', '34', color)} {title_badge}  {subtitle}")
        lines.append(f"{_c('│', '34', color)} {_c('Путь:', '1;36', color)} {_c(root_str, '1', color)}")
        lines.append(_c(bot_border, "34", color))

    if not report.issues:
        lines.append("")
        clean_badge = _c("  ✔ ЧИСТО  ", "1;42;30", color)
        if holiday:
            clean_msg = _c(
                "Нарушений регламента не найдено! Репозиторий сияет как новогодняя ёлка ★",
                "1;32",
                color,
            )
        else:
            clean_msg = _c("Нарушений регламента не найдено! Репозиторий готов к работе.", "1;32", color)
        lines.append(f"{clean_badge} {clean_msg}")
    else:
        grouped: dict[Path, list[AssetIssue]] = defaultdict(list)
        for issue in report.issues:
            grouped[issue.path].append(issue)

        lines.append("")
        has_dir_issues = any(i.details.get("is_dir") for i in report.issues)
        obj_label = "проблемных файлов и папок" if has_dir_issues else "проблемных файлов"
        lead_icon = _c("❄", "1;36", color) if holiday else _c("●", "31", color)
        lines.append(
            f"{lead_icon} Найдено {obj_label}: "
            f"{_c(str(report.problematic_files_count), '1;31', color)} "
            f"(ошибок: {_c(str(report.error_count), '1;31', color)}, "
            f"предупреждений: {_c(str(report.warning_count), '1;33', color)})"
        )
        lines.append("")

        for rel_path, file_issues in grouped.items():
            is_dir = any(i.details.get("is_dir") for i in file_issues)
            kind_word = "Папка:" if is_dir else "Файл:"
            marker = _c(f"❅ {kind_word}", "1;36", color) if holiday else _c(f"▸ {kind_word}", "1;34", color)
            file_name = _c(rel_path.as_posix(), "1", color)
            lines.append(f"{marker} {file_name}")

            for issue in file_issues:
                if issue.severity == Severity.ERROR:
                    sev_badge = _c(" ERROR ", "1;41;97", color)
                else:
                    sev_badge = _c(" WARN  ", "1;43;30", color)

                icon, type_code = _issue_type_style(issue.issue_type)
                type_label = _c(f"{icon} {issue.issue_type.value}", type_code, color)
                lines.append(f"  {sev_badge} {type_label}  {issue.message}")

                if issue.suggestion:
                    arrow = _c("✦ Совет:", "1;33", color) if holiday else _c("➜ Совет:", "1;36", color)
                    advice = _c(issue.suggestion, "32", color)
                    lines.append(f"          {arrow} {advice}")
            lines.append("")

    if report.renamed_files:
        lines.append("")
        ren_hdr = _c(
            f"✔ Автоматически переименовано файлов ({len(report.renamed_files)}):",
            "1;32",
            color,
        )
        lines.append(ren_hdr)
        for old_rel, new_rel in report.renamed_files:
            lines.append(
                f"  {_c('•', '32', color)} {old_rel.as_posix()}  "
                f"{_c('➜', '1;36', color)}  {_c(new_rel.as_posix(), '1;32', color)}"
            )
        lines.append("")

    if report.moved_files:
        moved_hdr = _c(
            f"❐ Перемещено проблемных файлов в _ReviewRequired ({len(report.moved_files)}):",
            "1;35",
            color,
        )
        lines.append(moved_hdr)
        for src_rel, dst_rel in report.moved_files:
            lines.append(
                f"  {_c('•', '35', color)} {src_rel.as_posix()}  "
                f"{_c('➜', '1;36', color)}  {_c(dst_rel.as_posix(), '33', color)}"
            )
        lines.append("")

    total_mb = report.total_bytes / (1024 * 1024)
    wasted_mb = report.duplicate_wasted_bytes / (1024 * 1024)
    by_type = {t: sum(1 for i in report.issues if i.issue_type == t) for t in IssueType}

    if holiday:
        summary_title = _c(" ❄ НОВОГОДНИЕ ИТОГИ ", "1;36", color)
        lines.append(_c("╭─", "32", color) + summary_title + _garland(25, color) + _c("─" * 18 + "╮", "32", color))
        border_l = _c("│", "32", color)
    else:
        summary_title = _c(" ИТОГИ ПРОВЕРКИ ", "1;36", color)
        lines.append(_c("╭─", "36", color) + summary_title + _c("─" * 48 + "╮", "36", color))
        border_l = _c("│", "36", color)

    dirs_part = f", папок: {_c(str(report.total_dirs), '1', color)}" if report.total_dirs > 0 else ""
    lines.append(
        f"{border_l} Проверено файлов: {_c(str(report.total_files), '1', color)}{dirs_part} "
        f"({_c(f'{total_mb:.2f} МБ', '36', color)}) за {_c(f'{report.elapsed_seconds:.3f} с', '1;32', color)}"
    )
    summary_parts = [
        _format_count("неверное имя", by_type[IssueType.INVALID_NAME], "1;31", color),
        _format_count("вес/текстура", by_type[IssueType.TOO_HEAVY], "1;33", color),
        _format_count("дубликаты", by_type[IssueType.DUPLICATE], "1;35", color),
        _format_count("запрещённые", by_type[IssueType.FORBIDDEN_FILE], "1;31", color),
    ]
    lines.append(f"{border_l} Нарушения: " + " | ".join(summary_parts))
    if wasted_mb > 0:
        lines.append(
            f"{border_l} "
            + _c(f"Потенциальная экономия места от удаления дубликатов: {wasted_mb:.2f} МБ", "1;33", color)
        )
    if holiday:
        wish = _c("★ Чистого кода и лёгких билдов в Новом году! ★", "1;33", color)
        lines.append(f"{border_l} {wish}")
        lines.append(_c("╰" + "─" * 65 + "╯", "32", color))
    else:
        lines.append(_c("╰" + "─" * 65 + "╯", "36", color))

    return "\n".join(lines)


def write_json_report(report: ScanReport, output_path: Path) -> None:
    payload = {
        "root": str(report.root),
        "total_files": report.total_files,
        "total_bytes": report.total_bytes,
        "elapsed_seconds": round(report.elapsed_seconds, 4),
        "problematic_files": report.problematic_files_count,
        "errors": report.error_count,
        "warnings": report.warning_count,
        "duplicate_wasted_bytes": report.duplicate_wasted_bytes,
        "renamed_files": [
            {"from": old.as_posix(), "to": new.as_posix()}
            for old, new in report.renamed_files
        ],
        "moved_files": [
            {"from": src.as_posix(), "to": dst.as_posix()}
            for src, dst in report.moved_files
        ],
        "issues": [
            {
                "path": issue.path.as_posix(),
                "type": issue.issue_type.value,
                "severity": issue.severity.value,
                "message": issue.message,
                "suggestion": issue.suggestion,
                "details": issue.details,
            }
            for issue in report.issues
        ],
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def write_markdown_report(report: ScanReport, output_path: Path) -> None:
    lines = [
        "# Отчёт проверки репозитория (TuderDev Asset Guard)",
        "",
        f"- **Корень:** `{report.root}`",
        f"- **Проверено файлов:** {report.total_files} ({report.total_bytes / (1024 * 1024):.2f} МБ)",
        f"- **Проблемных файлов:** {report.problematic_files_count}",
        f"- **Ошибок:** {report.error_count} | **Предупреждений:** {report.warning_count}",
        "",
    ]
    if not report.issues:
        lines.append("Нарушений регламента не обнаружено.")
    else:
        lines.extend([
            "| Файл | Тип | Уровень | Описание | Рекомендация |",
            "|---|---|---|---|---|",
        ])
        for issue in report.issues:
            lines.append(
                f"| `{issue.path.as_posix()}` | {issue.issue_type.value} | {issue.severity.value} | "
                f"{issue.message} | {issue.suggestion} |"
            )

    if report.renamed_files:
        lines.extend(["", "## Автоматически переименовано", ""])
        for old_rel, new_rel in report.renamed_files:
            lines.append(f"- `{old_rel.as_posix()}` -> `{new_rel.as_posix()}`")

    if report.moved_files:
        lines.extend(["", "## Перемещено в `_ReviewRequired`", ""])
        for src, dst in report.moved_files:
            lines.append(f"- `{src.as_posix()}` -> `{dst.as_posix()}`")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def next_report_pair(reports_dir: Path, prefix: str = "Отчёт") -> tuple[Path, Path]:
    """Возвращает пути (Отчёт_N.md, Отчёт_N.json) со следующим свободным номером N."""
    pattern = re.compile(rf"^{re.escape(prefix)}_(\d+)\.(?:md|json)$", re.IGNORECASE)
    max_num = 0
    if reports_dir.is_dir():
        for item in reports_dir.iterdir():
            if not item.is_file():
                continue
            match = pattern.match(item.name)
            if match:
                max_num = max(max_num, int(match.group(1)))
    next_num = max_num + 1
    return (
        reports_dir / f"{prefix}_{next_num}.md",
        reports_dir / f"{prefix}_{next_num}.json",
    )
