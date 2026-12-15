import asyncio
import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

import yt_dlp

from app.errors import InvalidVideoUrlError


@dataclass(frozen=True)
class VideoMetadata:
    url: str
    platform: str
    external_id: str
    title: str
    channel: str
    thumbnail_url: str
    duration_sec: int


_YT_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")


def parse_youtube_id(url: str) -> str | None:
    parsed = urlparse(url.strip())
    host = (parsed.hostname or "").lower()
    if host in {"youtu.be"}:
        candidate = parsed.path.lstrip("/").split("/")[0]
        return candidate if _YT_ID_RE.match(candidate) else None
    if host.endswith("youtube.com"):
        if parsed.path == "/watch":
            vid = parse_qs(parsed.query).get("v", [None])[0]
            return vid if vid and _YT_ID_RE.match(vid) else None
        for prefix in ("/shorts/", "/embed/", "/live/"):
            if parsed.path.startswith(prefix):
                candidate = parsed.path[len(prefix) :].split("/")[0]
                return candidate if _YT_ID_RE.match(candidate) else None
    return None


async def fetch_video_metadata(url: str) -> VideoMetadata:
    cleaned = url.strip()
    if not cleaned.startswith(("http://", "https://")):
        raise InvalidVideoUrlError("URL must start with http:// or https://")

    yt_id = parse_youtube_id(cleaned)
    platform = "youtube" if yt_id else "other"

    def _probe() -> VideoMetadata:
        opts = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": False,
        }
        try:
            with yt_dlp.YoutubeDL(opts) as ydl:
                info = ydl.extract_info(cleaned, download=False)
            ext_id = yt_id or str(info.get("id") or "")
            thumb = str(info.get("thumbnail") or "")
            if not thumb and yt_id:
                thumb = f"https://img.youtube.com/vi/{yt_id}/hqdefault.jpg"
            return VideoMetadata(
                url=cleaned,
                platform=platform,
                external_id=ext_id,
                title=str(info.get("title") or "Untitled Video"),
                channel=str(info.get("uploader") or info.get("channel") or "Unknown Channel"),
                thumbnail_url=thumb,
                duration_sec=int(info.get("duration") or 0),
            )
        except Exception:  # noqa: BLE001
            # Graceful fallback for YouTube URLs if yt-dlp metadata fetch is rate-limited
            if yt_id:
                return VideoMetadata(
                    url=cleaned,
                    platform="youtube",
                    external_id=yt_id,
                    title=f"YouTube Video ({yt_id})",
                    channel="YouTube",
                    thumbnail_url=f"https://img.youtube.com/vi/{yt_id}/hqdefault.jpg",
                    duration_sec=0,
                )
            raise InvalidVideoUrlError(f"Could not extract video metadata from URL: {cleaned}")

    return await asyncio.to_thread(_probe)
