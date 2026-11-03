"""Ссылки на видео психолога: принимаем только известные хостинги и строим URL для встраивания."""

import re
from urllib.parse import parse_qs, urlparse

_YOUTUBE_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_RUTUBE_ID = re.compile(r"^[0-9a-f]{32}$")
_VK_ID = re.compile(r"^video(-?\d+)_(\d+)$")


def to_embed_url(url: str) -> str | None:
    """URL плеера для <iframe> или None, если ссылка не поддерживается."""
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https"):
        return None
    host = (parsed.hostname or "").removeprefix("www.").removeprefix("m.")
    parts = [part for part in parsed.path.split("/") if part]

    video_id: str | None = None
    if host == "youtu.be" and parts:
        video_id = parts[0]
    elif host == "youtube.com":
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [None])[0]
        elif len(parts) == 2 and parts[0] in ("embed", "shorts", "live"):
            video_id = parts[1]
    if video_id is not None:
        return f"https://www.youtube-nocookie.com/embed/{video_id}" if _YOUTUBE_ID.match(video_id) else None

    if host == "rutube.ru" and len(parts) >= 2 and parts[0] in ("video", "shorts") and _RUTUBE_ID.match(parts[1]):
        return f"https://rutube.ru/play/embed/{parts[1]}"

    if host in ("vk.com", "vkvideo.ru") and len(parts) == 1 and (match := _VK_ID.match(parts[0])):
        return f"https://vk.com/video_ext.php?oid={match[1]}&id={match[2]}"
    return None
