import asyncio
import json

from workers import WorkerEntrypoint, Response
import asgi

from main import app, handle_update


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        if request.method == "POST" and request.url.endswith("/webhook"):
            update = json.loads(await request.text())
            self.ctx.waitUntil(asyncio.create_task(handle_update(update)))
            return Response("ok")

        return await asgi.fetch(app, request.js_object, self.env)