"""Фото психологов: проверка, перекодирование в WebP без метаданных, хранение на диске."""

import io
import uuid
from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import get_settings

MAX_UPLOAD_BYTES = 8 * 1024 * 1024
MAX_SIDE = 800
MEDIA_URL_PREFIX = "/api/v1/media/"
_PHOTO_DIR = "psychologists"


class InvalidImageError(ValueError):
    pass


def media_root() -> Path:
    return Path(get_settings().media_dir)


def save_photo(data: bytes) -> str:
    """Возвращает относительный путь сохранённого файла. EXIF (в т.ч. геометка) отбрасывается."""
    if len(data) > MAX_UPLOAD_BYTES:
        raise InvalidImageError("Файл больше 8 МБ")
    Image.MAX_IMAGE_PIXELS = 40_000_000  # защита от «бомб» распаковки
    try:
        with Image.open(io.BytesIO(data)) as image:
            if image.format not in ("JPEG", "PNG", "WEBP"):
                raise InvalidImageError("Поддерживаются JPG, PNG и WebP")
            image = ImageOps.exif_transpose(image).convert("RGB")
            image.thumbnail((MAX_SIDE, MAX_SIDE))
            relative = f"{_PHOTO_DIR}/{uuid.uuid4().hex}.webp"
            target = media_root() / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            image.save(target, "WEBP", quality=85)
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
        raise InvalidImageError("Файл не похож на изображение") from exc
    return relative


def delete_photo(relative: str | None) -> None:
    if not relative:
        return
    root = media_root().resolve()
    target = (root / relative).resolve()
    if target.is_relative_to(root):
        target.unlink(missing_ok=True)


def photo_url(relative: str | None) -> str | None:
    return f"{MEDIA_URL_PREFIX}{relative}" if relative else None
