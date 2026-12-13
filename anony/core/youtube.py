# Copyright (c) 2025 AnonymousX1025
# Licensed under the MIT License.
# This file is part of AnonXMusic


import os
import re
import random
import asyncio
import aiohttp
from pathlib import Path

from py_yt import Playlist, VideosSearch

import downloader
from anony import config, logger
from anony.helpers import Track, utils


class YouTube:
    def __init__(self):
        self.base = "https://www.youtube.com/watch?v="
        self.cookies = []
        self.checked = False
        self.cookie_dir = "anony/cookies"
        self.warned = False
        self.meta = {}  # video id -> (full title, seconds)
        self.regex = re.compile(
            r"(https?://)?(www\.|m\.|music\.)?"
            r"(youtube\.com/(watch\?v=|shorts/|playlist\?list=)|youtu\.be/)"
            r"([A-Za-z0-9_-]{11}|PL[A-Za-z0-9_-]+)([&?][^\s]*)?"
        )
        self.iregex = re.compile(
            r"https?://(?:www\.|m\.|music\.)?(?:youtube\.com|youtu\.be)"
            r"(?!/(watch\?v=[A-Za-z0-9_-]{11}|shorts/[A-Za-z0-9_-]{11}"
            r"|playlist\?list=PL[A-Za-z0-9_-]+|[A-Za-z0-9_-]{11}))\S*"
        )

    def get_cookies(self):
        if not self.checked:
            for file in os.listdir(self.cookie_dir):
                if file.endswith(".txt"):
                    self.cookies.append(f"{self.cookie_dir}/{file}")
            self.checked = True
        if not self.cookies:
            if not self.warned:
                self.warned = True
                logger.warning("Cookies are missing; downloads might fail.")
            return None
        return random.choice(self.cookies)

    async def save_cookies(self, urls: list[str]) -> None:
        logger.info("Saving cookies from urls...")
        async with aiohttp.ClientSession() as session:
            for url in urls:
                name = url.split("/")[-1]
                link = "https://batbin.me/raw/" + name
                async with session.get(link) as resp:
                    resp.raise_for_status()
                    with open(f"{self.cookie_dir}/{name}.txt", "wb") as fw:
                        fw.write(await resp.read())
        logger.info(f"Cookies saved in {self.cookie_dir}.")

    def valid(self, url: str) -> bool:
        return bool(re.match(self.regex, url))

    def invalid(self, url: str) -> bool:
        return bool(re.match(self.iregex, url))

    async def search(self, query: str, m_id: int, video: bool = False) -> Track | None:
        try:
            _search = VideosSearch(query, limit=1, with_live=False)
            results = await _search.next()
        except Exception:
            return None
        if results and results["result"]:
            data = results["result"][0]
            self._remember(data)
            return Track(
                id=data.get("id"),
                channel_name=data.get("channel", {}).get("name"),
                duration=data.get("duration"),
                duration_sec=utils.to_seconds(data.get("duration")),
                message_id=m_id,
                title=data.get("title")[:25],
                thumbnail=data.get("thumbnails", [{}])[-1].get("url").split("?")[0],
                url=data.get("link"),
                view_count=data.get("viewCount", {}).get("short"),
                video=video,
            )
        return None

    async def playlist(self, limit: int, user: str, url: str, video: bool) -> list[Track | None]:
        tracks = []
        try:
            plist = await Playlist.get(url)
            for data in plist["videos"][:limit]:
                self._remember(data)
                track = Track(
                    id=data.get("id"),
                    channel_name=data.get("channel", {}).get("name", ""),
                    duration=data.get("duration"),
                    duration_sec=utils.to_seconds(data.get("duration")),
                    title=data.get("title")[:25],
                    thumbnail=data.get("thumbnails")[-1].get("url").split("?")[0],
                    url=data.get("link").split("&list=")[0],
                    user=user,
                    view_count="",
                    video=video,
                )
                tracks.append(track)
        except Exception:
            pass
        return tracks

    def _remember(self, data: dict) -> None:
        try:
            seconds = utils.to_seconds(data.get("duration")) if data.get("duration") else 0
            self.meta[data.get("id")] = (data.get("title") or "", seconds)
        except Exception:
            pass

    async def _from_api(self, video_id: str, title: str, seconds: int) -> str | None:
        params = {"id": video_id, "title": title, "duration": str(seconds)}
        part = Path(f"downloads/{video_id}.part")
        try:
            timeout = aiohttp.ClientTimeout(total=180)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(f"{config.API_URL}/download", params=params,
                                       headers={"X-API-Key": config.API_KEY}) as resp:
                    if resp.status != 200:
                        logger.warning("Your API answered %s for %s", resp.status, video_id)
                        return None
                    ext = resp.headers.get("X-File-Ext", ".webm")
                    if ext not in downloader.AUDIO_EXTS:
                        return None
                    with open(part, "wb") as f:
                        async for chunk in resp.content.iter_chunked(65536):
                            f.write(chunk)
            return str(part.replace(f"downloads/{video_id}{ext}"))
        except Exception as ex:
            logger.warning("Your API could not be reached: %s", ex)
            return None
        finally:
            part.unlink(missing_ok=True)

    async def download(self, video_id: str, video: bool = False) -> str | None:
        path = downloader.cached(video_id, "downloads", video)
        if path:
            return path
        if video:
            return await asyncio.to_thread(
                downloader.youtube, video_id, "downloads", self.get_cookies(), True
            )
        title, seconds = self.meta.get(video_id, ("", 0))
        if config.API_URL and config.API_KEY:
            path = await self._from_api(video_id, title, seconds)
            if path:
                return path
        return await asyncio.to_thread(
            downloader.fetch, video_id, "downloads", title, seconds, self.get_cookies()
        )
