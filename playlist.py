"""Fetch video lists from playlist URLs (YouTube, etc.) via yt-dlp."""
from __future__ import annotations


class PlaylistError(Exception):
    pass


def is_fetchable_url(url: str) -> bool:
    u = (url or "").strip().lower()
    if not u.startswith("http"):
        return False
    return any(x in u for x in ("youtube.com", "youtu.be", "playlist", "list="))


def fetch_playlist_videos(url: str) -> list[tuple[str, str]]:
    """
    Return [(title, video_url), ...] for a playlist or single video URL.
    Requires yt-dlp: pip install yt-dlp
    """
    url = url.strip()
    if not is_fetchable_url(url):
        raise PlaylistError("Paste a valid YouTube playlist or video link.")

    try:
        import certifi
        import os

        os.environ.setdefault("SSL_CERT_FILE", certifi.where())
    except ImportError:
        pass

    try:
        import yt_dlp
    except ImportError as e:
        raise PlaylistError("Install yt-dlp: pip install yt-dlp") from e

    opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": "in_playlist",
        "skip_download": True,
        "ignoreerrors": True,
    }

    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as e:
        raise PlaylistError(f"Could not load playlist:\n{e}") from e

    if not info:
        raise PlaylistError("No data returned for that link.")

    entries = info.get("entries")
    if not entries:
        entries = [info]

    videos: list[tuple[str, str]] = []
    for entry in entries:
        if not entry:
            continue
        title = (entry.get("title") or "Untitled").strip()
        if title.lower() == "[private video]":
            title = "Private video"
        video_url = entry.get("url") or ""
        if not video_url:
            vid = entry.get("id")
            if vid:
                video_url = f"https://www.youtube.com/watch?v={vid}"
        if video_url:
            videos.append((title, video_url))

    if not videos:
        raise PlaylistError("No videos found. Check the link or try again.")

    return videos
