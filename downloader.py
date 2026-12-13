"""Song downloading, shared by the bot and by your own API (api_server.py).

YouTube is tried first. Hosting providers are often blocked by YouTube, so if
that fails the same song is looked up on SoundCloud.
"""

import logging
import re
from pathlib import Path

import yt_dlp

log = logging.getLogger("downloader")

AUDIO_EXTS = (".webm", ".m4a", ".mp3", ".opus", ".ogg")


class _Log:
    def debug(self, msg):
        pass

    def warning(self, msg):
        pass

    def error(self, msg):
        log.warning("yt-dlp: %s", msg)


def cached(video_id: str, outdir: str, video: bool = False) -> str | None:
    for ext in ((".mp4",) if video else AUDIO_EXTS):
        path = Path(outdir) / f"{video_id}{ext}"
        if path.exists() and path.stat().st_size > 0:
            return str(path)
    return None


def _options(outdir: str, video_id: str) -> dict:
    return {
        "outtmpl": f"{outdir}/{video_id}.%(ext)s",
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "geo_bypass": True,
        "socket_timeout": 20,
        "retries": 2,
        "logger": _Log(),
    }


def youtube(video_id: str, outdir: str, cookiefile: str | None = None,
            video: bool = False) -> str | None:
    opts = _options(outdir, video_id)
    opts["cookiefile"] = cookiefile
    opts["remote_components"] = ["ejs:github"]
    if video:
        opts["format"] = "bestvideo[height<=?720][ext=mp4]+bestaudio/best[height<=?720]"
        opts["merge_output_format"] = "mp4"
    else:
        opts["format"] = "bestaudio[ext=webm]/bestaudio/best"
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([f"https://www.youtube.com/watch?v={video_id}"])
    except Exception as ex:
        log.warning("YouTube download failed for %s: %s", video_id, ex)
    return cached(video_id, outdir, video)


def _words(text: str) -> set[str]:
    skip = {"official", "video", "audio", "song", "full", "lyrics", "lyrical", "hd", "the", "from"}
    return {w for w in re.findall(r"\w+", (text or "").lower()) if len(w) > 1 and w not in skip}


def pick(entries: list, title: str, duration: int) -> dict | None:
    """The SoundCloud result that is most likely the same song, or None."""
    wanted = _words(title)
    best, best_score = None, 0
    for entry in entries:
        if not entry:
            continue
        length = entry.get("duration") or 0
        # Rejects 30 second previews and hour long mixes.
        if duration and not 0.8 * duration <= length <= 1.2 * duration:
            continue
        if not duration and length < 60:
            continue
        score = len(wanted & _words(entry.get("title")))
        if score > best_score:
            best, best_score = entry, score
    return best


def soundcloud(video_id: str, title: str, duration: int, outdir: str) -> str | None:
    # YouTube titles carry extras after "|" or "(", which confuse the search.
    query = re.split(r"[|(\[]", title)[0].strip() or title
    try:
        with yt_dlp.YoutubeDL(_options(outdir, video_id) | {"ignoreerrors": True}) as ydl:
            found = ydl.extract_info(f"scsearch8:{query}", download=False) or {}
        entry = pick(found.get("entries") or [], title, duration)
        if not entry:
            log.warning("No matching SoundCloud track for %r", query)
            return None
        opts = _options(outdir, video_id)
        opts["format"] = "bestaudio[format_id!*=preview]"
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([entry["webpage_url"]])
    except Exception as ex:
        log.warning("SoundCloud download failed for %r: %s", query, ex)
    path = cached(video_id, outdir)
    if path:
        log.info("Using SoundCloud audio for %s (%r)", video_id, query)
    return path


def fetch(video_id: str, outdir: str, title: str = "", duration: int = 0,
          cookiefile: str | None = None) -> str | None:
    """Return a local audio file for the song, or None."""
    Path(outdir).mkdir(parents=True, exist_ok=True)
    path = cached(video_id, outdir) or youtube(video_id, outdir, cookiefile)
    if not path and title:
        path = soundcloud(video_id, title, duration, outdir)
    return path
