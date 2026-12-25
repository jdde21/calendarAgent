import asyncio
import json
from workers import WorkerEntrypoint, Response, env
import asgi
from main import app, handle_update
from workers import env
import hmac

SECRET_TOKEN = getattr(env, "SECRET_TOKEN", None)


class Default(WorkerEntrypoint):
    async def scheduled(self, controller, env, ctx):
        chat_id = int(self.env.CHAT_ID)
        prompt = "what are my events today and what are my unread emails today?"
        update = {"message": {"text": prompt, "chat": {"id": chat_id}}}
        await handle_update(update)

    async def fetch(self, request):
        received = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")

        if not hmac.compare_digest(received, SECRET_TOKEN):
            return Response("Forbidden", status=403)

        if request.method == "POST" and request.url.endswith("/webhook"):
            body = await request.text()
            await self.env.CHAT_QUEUE.send(body)
            return Response("ok")

        return await asgi.fetch(app, request.js_object, self.env)

    async def queue(self, batch, env=None, ctx=None):
        for message in batch.messages:
            try:
                update = json.loads(message.body)
                await handle_update(update)
            except Exception as e:
                print("handle_update error:", repr(e))
            message.ack()
