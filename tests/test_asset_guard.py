"""Юнит- и интеграционные тесты для TuderDev Asset Guard."""

from __future__ import annotations

import json
import struct
import sys
import tempfile
import threading
import unittest
import zlib
from pathlib import Path

_ROOT = str(Path(__file__).resolve().parent.parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from asset_guard.cli import _snapshot_dir, _watch_loop, build_parser, main
from asset_guard.config import _fallback_parse_toml, apply_preset, load_config
from asset_guard.image_probe import HAS_PILLOW, probe_texture
from asset_guard.models import IssueType, RulesConfig
from asset_guard.reporter import next_report_pair, render_console_report
from asset_guard.scanner import REPORTS_DIR_NAME, run_scan


def make_png(path: Path, width: int, height: int, rgb: tuple[int, int, int] = (10, 20, 30)) -> None:
    row = b"\x00" + bytes(rgb) * width
    compressed = zlib.compress(row * height, level=1)

    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


class AssetGuardTests(unittest.TestCase):
    def test_naming_catches_chaotic_and_cyrillic_names(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_png(root / "t_good_brick_d.png", 512, 512)
            make_png(root / "texture_final_v2_new.png", 512, 512)
            make_png(root / "Герой (1).png", 512, 512)

            report = run_scan(root, RulesConfig())
            invalid = [i for i in report.issues if i.issue_type == IssueType.INVALID_NAME]
            bad_names = {i.path.name for i in invalid}

            self.assertNotIn("t_good_brick_d.png", bad_names)
            self.assertIn("texture_final_v2_new.png", bad_names)
            self.assertIn("Герой (1).png", bad_names)

    def test_unreal_preset_requires_prefixes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_png(root / "T_BrickWall_D.png", 512, 512)
            make_png(root / "BrickWall_D.png", 512, 512)

            cfg = apply_preset(RulesConfig(), "unreal")
            report = run_scan(root, cfg)
            invalid_paths = [i.path.name for i in report.issues if i.issue_type == IssueType.INVALID_NAME]

            self.assertEqual(invalid_paths, ["BrickWall_D.png"])

    def test_detects_exact_duplicates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_png(root / "a_wood.png", 256, 256, (100, 50, 20))
            (root / "sub").mkdir()
            (root / "sub/b_wood_alias.png").write_bytes((root / "a_wood.png").read_bytes())

            report = run_scan(root, RulesConfig())
            dups = [i for i in report.issues if i.issue_type == IssueType.DUPLICATE]
            self.assertEqual(len(dups), 1)
            self.assertEqual(dups[0].path.as_posix(), "sub/b_wood_alias.png")
            self.assertGreater(report.duplicate_wasted_bytes, 0)

    def test_detects_oversized_and_npot_textures(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_png(root / "t_4k.png", 4096, 4096)
            make_png(root / "t_npot.png", 1000, 1000)
            make_png(root / "ui/main_bg.png", 1920, 1080)  # UI exempt from NPOT

            report = run_scan(root, RulesConfig())
            heavy_paths = {i.path.as_posix() for i in report.issues if i.issue_type == IssueType.TOO_HEAVY}

            self.assertIn("t_4k.png", heavy_paths)
            self.assertIn("t_npot.png", heavy_paths)
            self.assertNotIn("ui/main_bg.png", heavy_paths)

    def test_explicit_file_list_and_cli_exit_code(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            good = root / "t_ok.png"
            bad = root / "Bad File final.png"
            make_png(good, 256, 256)
            make_png(bad, 256, 256)

            list_file = root / "paths.txt"
            list_file.write_text(f"{good}\n", encoding="utf-8")

            exit_ok = main([str(root), "--paths-file", str(list_file), "--no-color"])
            self.assertEqual(exit_ok, 0)

            json_out = root / "report.json"
            exit_fail = main([str(root), "--files", str(bad), "--json", str(json_out), "--no-color"])
            self.assertEqual(exit_fail, 1)
            data = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(data["errors"], 1)

    def test_config_loading(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".assetguard.toml").write_text(
                '[textures]\nmax_width = 512\nmax_height = 512\n',
                encoding="utf-8",
            )
            cfg = load_config(root)
            self.assertEqual(cfg.max_texture_width, 512)

    def test_install_hook_creates_pre_commit(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git" / "hooks").mkdir(parents=True)
            code = main([str(root), "--install-hook"])
            self.assertEqual(code, 0)
            hook = root / ".git" / "hooks" / "pre-commit"
            self.assertTrue(hook.is_file())
            self.assertIn("asset_guard", hook.read_text(encoding="utf-8"))

    def test_fallback_toml_parser_handles_default_template(self) -> None:
        cfg_text = (Path(_ROOT) / ".assetguard.toml").read_text(encoding="utf-8")
        parsed = _fallback_parse_toml(cfg_text)
        self.assertEqual(parsed["naming"]["style"], "snake_case")
        self.assertEqual(parsed["textures"]["max_width"], 2048)
        self.assertIn("final", parsed["naming"]["banned_words"])

    def test_console_report_color_and_no_color(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_png(root / "Bad File.png", 256, 256)
            report = run_scan(root, RulesConfig())

            colored = render_console_report(report, force_color=True)
            plain = render_console_report(report, no_color=True)

            self.assertIn("\033[", colored)
            self.assertIn("\033[1;41;97m ERROR ", colored)
            self.assertIn("\033[1;42;97m", colored)
            self.assertIn("\033[1;43;30m", colored)
            self.assertNotIn("\033[", plain)
            self.assertIn("TUDERDEV ASSET GUARD", plain)
            self.assertIn("Эльфийский Страж Архивов", plain)
            self.assertIn("ИТОГИ ПРОВЕРКИ", plain)
            self.assertNotIn("НОВОГОД", plain)
            # Все символы оформления поддерживаются стандартными шрифтами cmd.exe (.bat)
            for unsupported in "✦✧❦❧◈✔✖❐⊘❄❅╭╮╰╯➜":
                self.assertNotIn(unsupported, plain)

    def test_snapshot_detects_new_file_for_watch_mode(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cfg = RulesConfig()
            make_png(root / "t_one.png", 256, 256)
            snap1 = _snapshot_dir(root, cfg)

            make_png(root / "Bad File.png", 256, 256)
            snap2 = _snapshot_dir(root, cfg)

            self.assertNotEqual(snap1, snap2)
            self.assertIn("Bad File.png", snap2)

    def test_probe_texture_reads_exact_jpeg_and_image_formats(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Минимальный валидный JPEG 1920x1080 (SOF0 с precision=8)
            sof0_payload = struct.pack(">BHHB", 8, 1080, 1920, 3) + b"\x01\x11\x00\x02\x11\x01\x03\x11\x01"
            jpg_bytes = b"\xff\xd8\xff\xc0" + struct.pack(">H", len(sof0_payload) + 2) + sof0_payload + b"\xff\xd9"
            jpg_path = root / "sample.jpg"
            jpg_path.write_bytes(jpg_bytes)

            info = probe_texture(jpg_path)
            self.assertIsNotNone(info)
            assert info is not None
            self.assertEqual((info.width, info.height, info.channels, info.format_name), (1920, 1080, 3, "JPEG"))

            if HAS_PILLOW:
                from PIL import Image

                for ext, fmt, size in (
                    ("jpg", "JPEG", (1280, 720)),
                    ("png", "PNG", (512, 256)),
                    ("webp", "WEBP", (640, 480)),
                    ("bmp", "BMP", (320, 240)),
                    ("gif", "GIF", (128, 64)),
                    ("tga", "TGA", (256, 256)),
                ):
                    p = root / f"img_{ext}.{ext}"
                    Image.new("RGB", size, (10, 20, 30)).save(p, format=fmt)
                    res = probe_texture(p)
                    self.assertIsNotNone(res, f"Failed probing {ext}")
                    assert res is not None
                    self.assertEqual((res.width, res.height), size, f"Wrong size for {ext}")

    def test_watch_loop_stops_immediately_on_stop_event(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_png(root / "t_ok.png", 256, 256)
            args = build_parser().parse_args([str(root), "--watch", "--no-color", "--interval", "5.0"])
            stop = threading.Event()
            threading.Timer(0.1, stop.set).start()
            code = _watch_loop(args, root, stop_event=stop)
            self.assertEqual(code, 0)

    def test_checks_bad_folder_names_empty_dirs_and_folder_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_png(root / "Новая папка (1)" / "t_ok.png", 256, 256)
            (root / "empty_folder").mkdir()
            make_png(root / "valid_assets" / "t_clean.png", 256, 256)

            report = run_scan(root, RulesConfig())
            dir_issues = [i for i in report.issues if i.details.get("is_dir")]
            flagged_dirs = {i.path.as_posix(): i for i in dir_issues}

            self.assertIn("Новая папка (1)", flagged_dirs)
            self.assertIn("empty_folder", flagged_dirs)
            self.assertNotIn("valid_assets", flagged_dirs)

            # Передача нескольких папок через explicit_paths (--files / Drag & Drop)
            multi_report = run_scan(
                root,
                RulesConfig(),
                explicit_paths=[root / "Новая папка (1)", root / "valid_assets"],
            )
            self.assertEqual(multi_report.total_files, 2)
            self.assertTrue(any(i.path.as_posix() == "Новая папка (1)" for i in multi_report.issues))

    def test_clean_flag_moves_problematic_files_to_review_required(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_png(root / "assets" / "t_valid.png", 256, 256)
            make_png(root / "assets" / "Bad Final.png", 256, 256)
            make_png(root / "assets" / "t_4k.png", 4096, 4096)
            make_png(root / "assets" / "t_dup_src.png", 128, 128, (50, 60, 70))
            (root / "assets" / "dup_copy.png").write_bytes(
                (root / "assets" / "t_dup_src.png").read_bytes()
            )
            # Заранее создадим конфликтный файл в _ReviewRequired, чтобы проверить защиту от перезаписи
            (root / "_ReviewRequired" / "assets").mkdir(parents=True)
            (root / "_ReviewRequired" / "assets" / "Bad Final.png").write_bytes(b"existing")

            json_out = root / "clean_report.json"
            code = main([str(root), "--clean", "--json", str(json_out), "--no-color"])
            self.assertEqual(code, 1)

            # Чистые файлы остались на месте
            self.assertTrue((root / "assets" / "t_valid.png").is_file())
            self.assertTrue((root / "assets" / "t_dup_src.png").is_file())

            # Проблемные файлы перемещены в _ReviewRequired
            self.assertFalse((root / "assets" / "Bad Final.png").exists())
            self.assertFalse((root / "assets" / "t_4k.png").exists())
            self.assertFalse((root / "assets" / "dup_copy.png").exists())

            self.assertTrue((root / "_ReviewRequired" / "assets" / "Bad Final_1.png").is_file())
            self.assertTrue((root / "_ReviewRequired" / "assets" / "t_4k.png").is_file())
            self.assertTrue((root / "_ReviewRequired" / "assets" / "dup_copy.png").is_file())

            data = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(len(data["moved_files"]), 3)

            # Повторный скан игнорирует _ReviewRequired и считает проект чистым
            second_report = run_scan(root, RulesConfig())
            self.assertEqual(second_report.error_count, 0)
            self.assertEqual(second_report.warning_count, 0)

            # Передача одиночного файла напрямую в positional target
            single_bad = root / "_ReviewRequired" / "assets" / "t_4k.png"
            self.assertEqual(main([str(single_bad), "--no-color"]), 1)

    def test_fix_names_and_clean_together(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # Файл, у которого проблема ТОЛЬКО в имени -> должен переименоваться и остаться
            make_png(root / "assets" / "Герой Финальный (1).png", 256, 256)
            (root / "assets" / "Герой Финальный (1).png.meta").write_text("guid: 123\n", encoding="utf-8")

            # Смена только регистра на Windows (Image.jpg -> image.jpg)
            sof0_payload = struct.pack(">BHHB", 8, 256, 256, 3) + b"\x01\x11\x00\x02\x11\x01\x03\x11\x01"
            jpg_bytes = b"\xff\xd8\xff\xc0" + struct.pack(">H", len(sof0_payload) + 2) + sof0_payload + b"\xff\xd9"
            (root / "assets" / "Image.jpg").write_bytes(jpg_bytes)

            # Файл и с плохим именем, и тяжёлый (4K) -> сначала переименуется, потом уйдёт в _ReviewRequired
            make_png(root / "assets" / "Big Sky Final.png", 4096, 4096)

            json_out = root / "fix_clean.json"
            md_out = root / "fix_clean.md"
            main([str(root), "--fix-names", "--clean", "--json", str(json_out), "--markdown", str(md_out), "--no-color"])

            self.assertTrue((root / "assets" / "geroy_1.png").is_file())
            self.assertTrue((root / "assets" / "geroy_1.png.meta").is_file())
            self.assertTrue((root / "assets" / "image.jpg").is_file())
            # Проверка фактического регистра имени файла на диске
            names_on_disk = {p.name for p in (root / "assets").iterdir()}
            self.assertIn("image.jpg", names_on_disk)
            self.assertNotIn("Image.jpg", names_on_disk)

            # 4K-файл переименовался в big_sky.png и ушёл в _ReviewRequired
            self.assertFalse((root / "assets" / "Big Sky Final.png").exists())
            self.assertFalse((root / "assets" / "big_sky.png").exists())
            self.assertTrue((root / "_ReviewRequired" / "assets" / "big_sky.png").is_file())

            data = json.loads(json_out.read_text(encoding="utf-8"))
            self.assertEqual(len(data["renamed_files"]), 3)
            self.assertEqual(len(data["moved_files"]), 1)
            self.assertIn("Автоматически переименовано", md_out.read_text(encoding="utf-8"))

            # Повторная проверка проекта чиста
            second = run_scan(root, RulesConfig())
            self.assertEqual(second.error_count, 0)
            self.assertEqual(second.warning_count, 0)

    def test_sequential_reports_created_in_reports_dir(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            make_png(root / "assets" / "player_icon.png", 64, 64)

            reports_dir = root / REPORTS_DIR_NAME
            md1, json1 = next_report_pair(reports_dir)
            self.assertEqual(md1.name, "Отчёт_1.md")
            self.assertEqual(json1.name, "Отчёт_1.json")

            # Два последовательных запуска с --auto-report создают Отчёт_1 и Отчёт_2
            main([str(root), "--auto-report", "--no-color"])
            main([str(root), "--auto-report", "--no-color"])

            self.assertTrue((reports_dir / "Отчёт_1.md").is_file())
            self.assertTrue((reports_dir / "Отчёт_1.json").is_file())
            self.assertTrue((reports_dir / "Отчёт_2.md").is_file())
            self.assertTrue((reports_dir / "Отчёт_2.json").is_file())

            # Если есть только Отчёт_4.json (без .md), следующий номер должен быть 5
            (reports_dir / "Отчёт_4.json").write_text("{}", encoding="utf-8")
            md5, json5 = next_report_pair(reports_dir)
            self.assertEqual(md5.name, "Отчёт_5.md")
            self.assertEqual(json5.name, "Отчёт_5.json")

            # Сама папка Отчёты игнорируется при проверке репозитория
            scan = run_scan(root, RulesConfig())
            self.assertEqual(scan.total_files, 1)
            self.assertEqual(scan.error_count, 0)
            self.assertEqual(scan.warning_count, 0)


if __name__ == "__main__":
    unittest.main()
