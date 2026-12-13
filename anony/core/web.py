import asyncio
import os

import aiohttp
from aiohttp import web

from anony import logger, tasks


async def _health(_):
    return web.Response(text="ok")


async def _keep_alive(url: str):
    # Render's free web services sleep after 15 minutes without web traffic.
    async with aiohttp.ClientSession() as session:
        while True:
            await asyncio.sleep(600)
            try:
                async with session.get(url):
                    pass
            except Exception as ex:
                logger.warning("Keep-alive failed: %s", ex)


async def start():
    server = web.Application()
    server.router.add_get("/", _health)
    server.router.add_get("/health", _health)
    runner = web.AppRunner(server, access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", int(os.getenv("PORT", 8000))).start()

    base = os.getenv("RENDER_EXTERNAL_URL")
    if base:
        tasks.append(asyncio.create_task(_keep_alive(base.rstrip("/") + "/health")))
