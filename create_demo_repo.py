"""Генератор тестового инди-репозитория с типичными проблемами ассетов для демонстрации."""

from __future__ import annotations

import os
import shutil
import struct
import zlib
from pathlib import Path


def _write_minimal_png(path: Path, width: int, height: int, rgb: tuple[int, int, int] = (80, 140, 220)) -> None:
    """Создаёт валидный PNG нужного разрешения без внешних библиотек."""
    row = b"\x00" + bytes(rgb) * width
    raw_data = row * height
    compressed = zlib.compress(raw_data, level=1)

    def chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png_bytes = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", compressed) + chunk(b"IEND", b"")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png_bytes)


def build_demo_repo(target: Path) -> None:
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)

    # 1. Валидные файлы
    _write_minimal_png(target / "assets/textures/t_brick_wall_d.png", 512, 512, (160, 70, 50))
    _write_minimal_png(target / "assets/textures/ui/main_menu_banner.png", 1920, 1080, (30, 30, 80))
    (target / "assets/audio").mkdir(parents=True, exist_ok=True)
    (target / "assets/audio/sfx_jump_01.wav").write_bytes(b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 64)
    (target / "scripts").mkdir(parents=True, exist_ok=True)
    (target / "scripts/player_controller.py").write_text("class PlayerController:\n    pass\n", encoding="utf-8")

    # 2. Нарушения имён (как в кейсе TuderDev!)
    _write_minimal_png(target / "assets/textures/texture_final_v2_new.png", 512, 512, (120, 120, 120))
    _write_minimal_png(target / "assets/textures/Герой Финальный (1).png", 256, 256, (200, 180, 40))
    (target / "assets/audio/Boss Battle Theme Final.wav").write_bytes(b"RIFF" + b"\x01" * 128)

    # 3. Точный дубликат под другим именем и в другой папке
    _write_minimal_png(target / "assets/textures/t_wood_floor_d.png", 1024, 1024, (110, 75, 40))
    (target / "assets/old_backup").mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        target / "assets/textures/t_wood_floor_d.png",
        target / "assets/old_backup/wood_copy.png",
    )

    # 4. Слишком тяжёлые / огромные текстуры (4K и не степень двойки + большой файл > 5 МБ)
    _write_minimal_png(target / "assets/textures/env_sky_4k.png", 4096, 4096, (20, 40, 100))
    _write_minimal_png(target / "assets/textures/ground_npot.png", 1500, 1500, (90, 120, 60))

    heavy_bin = target / "assets/textures/raw_noise_heavy.png"
    # Валидный PNG 1024x1024 с крупным payload (> 5.5 МБ)
    row = b"\x00" + bytes((10, 10, 10)) * 1024
    compressed = zlib.compress(row * 1024, level=1)

    def _chunk(tag: bytes, payload: bytes) -> bytes:
        crc = zlib.crc32(tag + payload) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + tag + payload + struct.pack(">I", crc)

    ihdr = struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)
    heavy_bin.parent.mkdir(parents=True, exist_ok=True)
    heavy_bin.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", ihdr)
        + _chunk(b"IDAT", compressed)
        + _chunk(b"tEXt", b"Comment\x00" + os.urandom(5_600_000))
        + _chunk(b"IEND", b"")
    )

    # 5. Запрещённый исходник фотошопа и служебный файл Unity (который должен игнорироваться)
    (target / "assets/textures/character_concept.psd").write_bytes(b"8BPS" + b"\x00" * 1024)
    (target / "assets/textures/t_brick_wall_d.png.meta").write_text("fileFormatVersion: 2\n", encoding="utf-8")

    # Папка Unity Library — должна полностью пропускаться
    (target / "Library/TempCache").mkdir(parents=True, exist_ok=True)
    (target / "Library/TempCache/Игнорируемый файл final.png").write_bytes(b"\x00" * 1024)


if __name__ == "__main__":
    demo_dir = Path(__file__).resolve().parent / "demo_game_repo"
    build_demo_repo(demo_dir)
    print(f"Демо-репозиторий создан: {demo_dir}")
