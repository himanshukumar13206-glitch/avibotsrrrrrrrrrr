"""Your own song API.

    API_KEY=<long random text> python api_server.py

GET /health
GET /search?q=<name>                        header X-API-Key
GET /download?id=<id>&title=<t>&duration=<s>  header X-API-Key
"""

import asyncio
import hmac
import logging
import os
import re
from pathlib import Path

import yt_dlp
from aiohttp import web

import downloader

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

OUTDIR = os.getenv("API_CACHE_DIR", "api_cache")
MAX_FILES = int(os.getenv("API_CACHE_FILES", 50))
VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")


@web.middleware
async def auth(request, handler):
    if request.path not in ("/", "/health"):
        given = request.headers.get("X-API-Key", "")
        if not hmac.compare_digest(given.encode(), request.app["key"].encode()):
            return web.json_response({"error": "wrong or missing API key"}, status=401)
    return await handler(request)


async def health(_):
    return web.json_response({"ok": True})


def _search(query: str) -> list:
    with yt_dlp.YoutubeDL({"quiet": True, "extract_flat": True}) as ydl:
        found = ydl.extract_info(f"ytsearch5:{query}", download=False)
    return [{"id": e["id"], "title": e.get("title"), "duration": e.get("duration")}
            for e in found.get("entries", [])]


async def search(request):
    query = request.query.get("q", "").strip()
    if not query:
        return web.json_response({"error": "q is required"}, status=400)
    try:
        return web.json_response({"results": await asyncio.to_thread(_search, query)})
    except Exception as ex:
        logging.warning("search failed: %s", ex)
        return web.json_response({"error": "search failed"}, status=502)


def _trim():
    files = sorted(Path(OUTDIR).glob("*"), key=lambda p: p.stat().st_mtime)
    for old in files[:-MAX_FILES]:
        old.unlink(missing_ok=True)


async def download(request):
    video_id = request.query.get("id", "")
    if not VIDEO_ID.match(video_id):
        return web.json_response({"error": "bad video id"}, status=400)
    duration = request.query.get("duration", "0")
    async with request.app["limit"]:
        path = await asyncio.to_thread(
            downloader.fetch, video_id, OUTDIR, request.query.get("title", ""),
            int(duration) if duration.isdigit() else 0, request.app["cookies"],
        )
    if not path:
        return web.json_response({"error": "download failed"}, status=502)
    _trim()
    return web.FileResponse(path, headers={"X-File-Ext": Path(path).suffix})


def build(key: str) -> web.Application:
    if len(key) < 16:
        raise SystemExit("Set API_KEY to at least 16 random characters.")
    app = web.Application(middlewares=[auth])
    app["key"] = key
    app["limit"] = asyncio.Semaphore(2)
    app["cookies"] = None
    if os.getenv("COOKIES"):
        Path("api_cookies.txt").write_text(os.environ["COOKIES"])
        app["cookies"] = "api_cookies.txt"
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    app.router.add_get("/search", search)
    app.router.add_get("/download", download)
    return app


if __name__ == "__main__":
    web.run_app(build(os.getenv("API_KEY", "")), port=int(os.getenv("API_PORT", os.getenv("PORT", 8080))),
                access_log=None)
