"""Быстрое чтение метаданных текстур без загрузки всего файла в память."""

from __future__ import annotations

import hashlib
import struct
from pathlib import Path

from .models import TextureInfo

try:
    from PIL import Image  # type: ignore

    HAS_PILLOW = True
except ImportError:
    Image = None  # type: ignore
    HAS_PILLOW = False


def _probe_png(head: bytes) -> TextureInfo | None:
    if len(head) >= 24 and head[:8] == b"\x89PNG\r\n\x1a\n" and head[12:16] == b"IHDR":
        width, height = struct.unpack(">II", head[16:24])
        color_type = head[25] if len(head) > 25 else 6
        channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(color_type, 4)
        return TextureInfo(width=width, height=height, format_name="PNG", channels=channels)
    return None


def _probe_gif(head: bytes) -> TextureInfo | None:
    if len(head) >= 10 and head[:6] in (b"GIF87a", b"GIF89a"):
        width, height = struct.unpack("<HH", head[6:10])
        return TextureInfo(width=width, height=height, format_name="GIF", channels=4)
    return None


def _probe_bmp(head: bytes) -> TextureInfo | None:
    if len(head) >= 26 and head[:2] == b"BM":
        dib_size = struct.unpack("<I", head[14:18])[0]
        if dib_size == 12 and len(head) >= 22:
            width, height = struct.unpack("<HH", head[18:22])
            return TextureInfo(width=width, height=height, format_name="BMP", channels=3)
        width, height = struct.unpack("<ii", head[18:26])
        return TextureInfo(width=abs(width), height=abs(height), format_name="BMP", channels=3)
    return None


def _probe_tga(head: bytes) -> TextureInfo | None:
    if len(head) >= 18:
        image_type = head[2]
        bpp = head[16]
        if image_type in (1, 2, 3, 9, 10, 11) and bpp in (8, 15, 16, 24, 32):
            width, height = struct.unpack("<HH", head[12:16])
            if width > 0 and height > 0:
                channels = 4 if bpp == 32 else 3
                return TextureInfo(width=width, height=height, format_name="TGA", channels=channels)
    return None


def _probe_webp(head: bytes) -> TextureInfo | None:
    if len(head) < 30 or head[:4] != b"RIFF" or head[8:12] != b"WEBP":
        return None
    chunk = head[12:16]
    if chunk == b"VP8X" and len(head) >= 30:
        w = int.from_bytes(head[24:27], "little") + 1
        h = int.from_bytes(head[27:30], "little") + 1
        return TextureInfo(width=w, height=h, format_name="WEBP", channels=4)
    if chunk == b"VP8L" and len(head) >= 25 and head[20] == 0x2F:
        b = struct.unpack("<I", head[21:25])[0]
        w = (b & 0x3FFF) + 1
        h = ((b >> 14) & 0x3FFF) + 1
        return TextureInfo(width=w, height=h, format_name="WEBP", channels=4)
    if chunk == b"VP8 " and len(head) >= 30 and head[23:26] == b"\x9d\x01\x2a":
        w, h = struct.unpack("<HH", head[26:30])
        return TextureInfo(width=w & 0x3FFF, height=h & 0x3FFF, format_name="WEBP", channels=3)
    return None


def _probe_jpeg(path: Path) -> TextureInfo | None:
    with path.open("rb") as fh:
        if fh.read(2) != b"\xff\xd8":
            return None
        while True:
            byte = fh.read(1)
            if not byte:
                return None
            while byte == b"\xff":
                marker = fh.read(1)
                if not marker:
                    return None
                if marker != b"\xff":
                    break
            else:
                continue

            m = marker[0]
            if m in (0x00, 0xD8, 0xD9, 0x01) or (0xD0 <= m <= 0xD7):
                continue
            if m == 0xDA:  # Start of Scan (SOS) — дальше только сжатые пиксели
                return None
            seg_len_bytes = fh.read(2)
            if len(seg_len_bytes) < 2:
                return None
            seg_len = struct.unpack(">H", seg_len_bytes)[0]
            if seg_len < 2:
                return None
            if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                # Структура SOF: 1 байт precision + 2 байта height + 2 байта width + 1 байт components
                sof = fh.read(6)
                if len(sof) < 6:
                    return None
                _precision, height, width, components = struct.unpack(">BHHB", sof)
                return TextureInfo(width=width, height=height, format_name="JPEG", channels=components)
            fh.seek(seg_len - 2, 1)


def probe_texture(path: Path) -> TextureInfo | None:
    """Возвращает размеры и формат текстуры, не декодируя пиксели без нужды."""
    ext = path.suffix.lower()
    try:
        with path.open("rb") as fh:
            head = fh.read(64)
    except OSError:
        return None

    if ext == ".png" or head.startswith(b"\x89PNG"):
        info = _probe_png(head)
        if info:
            return info
    if ext in (".jpg", ".jpeg") or head.startswith(b"\xff\xd8"):
        try:
            info = _probe_jpeg(path)
            if info:
                return info
        except OSError:
            pass
    if ext == ".webp" or (head[:4] == b"RIFF" and head[8:12] == b"WEBP"):
        info = _probe_webp(head)
        if info:
            return info
    if ext == ".gif" or head[:3] == b"GIF":
        info = _probe_gif(head)
        if info:
            return info
    if ext == ".bmp" or head[:2] == b"BM":
        info = _probe_bmp(head)
        if info:
            return info
    if ext == ".tga":
        info = _probe_tga(head)
        if info:
            return info

    # Фолбэк через Pillow для DDS, TIFF, PSD и нестандартных заголовков
    if HAS_PILLOW and Image is not None:
        try:
            with Image.open(path) as img:
                channels = len(img.getbands()) if hasattr(img, "getbands") else 4
                return TextureInfo(
                    width=img.width,
                    height=img.height,
                    format_name=(img.format or ext.lstrip(".").upper()),
                    channels=channels,
                )
        except Exception:
            return None

    return None


def compute_pixel_hash(path: Path) -> str | None:
    """Хеш декодированных RGBA-пикселей (ловит пересохранённые дубликаты картинок)."""
    if not HAS_PILLOW or Image is None:
        return None
    try:
        with Image.open(path) as img:
            rgba = img.convert("RGBA")
            hasher = hashlib.sha256()
            hasher.update(struct.pack("<II", rgba.width, rgba.height))
            hasher.update(rgba.tobytes())
            return hasher.hexdigest()
    except Exception:
        return None
