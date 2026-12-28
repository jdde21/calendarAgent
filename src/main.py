import os
import httpx
from pydantic import BaseModel
from fastapi import FastAPI, Request, HTTPException, Header, status, BackgroundTasks
from chatbot_gemini import chatbot
from workers import env
from shared.utils import gcall, get_access_token, get_client, embed, ingest, retrieve
import json
from fastapi.responses import HTMLResponse


BOT_TOKEN = getattr(env, "BOT_TOKEN", None)
EMAIL = getattr(env, "EMAIL", None)
TELEGRAM_API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"

    
app = FastAPI()
http_client = httpx.AsyncClient()
    
async def send_telegram_message(chat_id: int, text: str):
    url = f"{TELEGRAM_API_URL}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        #"parse_mode": "Markdown"  # Optional: allows **bold**, *italic*, `code`, etc.
    }
    
    async with httpx.AsyncClient() as client:
        print("message is: ", text)
        try:
            response = await client.post(url, json=payload)
            print("status:", response.status_code, response.text)
            return response.json()
        except Exception as e:
            print("send failed:", type(e).__name__, repr(e))
            raise
  
async def actually_send(draft: dict) -> dict:
    import base64
    from email.message import EmailMessage 
    token_info = json.loads(env.TOKEN_JSON)
    access_token = await get_access_token(token_info)

    msg = EmailMessage()
    msg["To"] = draft["to"]
    msg["Subject"] = draft["subject"]
    msg.set_content(draft["body"])

    gmail_raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()

    return await gcall(
        "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
        access_token,
        method="POST",
        body={"raw": gmail_raw},
    )

async def download_file(file_id: str) -> bytes:
    r = await http_client.get(
        f"{TELEGRAM_API_URL}/getFile",
        params={"file_id": file_id},
    )
    r.raise_for_status()
    path = r.json()["result"]["file_path"]

    r = await http_client.get(f"https://api.telegram.org/file/bot{BOT_TOKEN}/{path}")
    r.raise_for_status()
    return r.content

async def handle_update(update: dict):

    cb = update.get("callback_query")
    message = update.get("message")
    if message:
        document = message.get("document")
    if cb:
        action, draft_id = cb["data"].split(":", 1)
        chat_id = cb["message"]["chat"]["id"]
        raw = await env.DRAFTS.get(draft_id)

        if not raw:
            reply = "That draft expired."
        elif action == "send":
            res = await actually_send(json.loads(raw))
            print(res)
            reply = "Sent ✅"
        else:
            reply = "Cancelled."
        await env.DRAFTS.delete(draft_id)

        # stop the button's loading spinner
        await http_client.post(
            f"{TELEGRAM_API_URL}/answerCallbackQuery",
            json={"callback_query_id": cb["id"]},
        )
        
        await send_telegram_message(chat_id, reply)
    elif document:
        fileID, fileName = document["file_id"], document["file_name"]
        data = await download_file(fileID)
        texts = data.decode("utf-8")
        GOOGLE_API_KEY = getattr(env, "GOOGLE_API_KEY", None)
        client = get_client(GOOGLE_API_KEY)
        await embed(client, texts)
        await ingest(client, fileName, texts)
        await send_telegram_message(chat_id, "Document has been saved into the memory")

    else:
        user_text = update["message"]["text"]
        chat_id = update["message"]["chat"]["id"]
        try:
            response = await chatbot(user_text)
            final_reply = response.text
    
            for c in response.confirmations:
                await ask_confirmation(chat_id, c["draft_id"], c["draft"])
        except Exception as e:
            print(f"chatbot failed: {type(e).__name__}: {e}")
            final_reply = "Something went wrong, please try again."
        
        await send_telegram_message(chat_id, final_reply)


    # print(f"Chat ID from message: {chat_id}")
    # print(f"Message: {sent}")

async def ask_confirmation(chat_id: int, draft_id: str, draft: dict):
    text = f"Send this email?\n\nTo: {draft['to']}\nSubject: {draft['subject']}\n\n{draft['body']}"
    await http_client.post(
        f"{TELEGRAM_API_URL}/sendMessage",
        json={
            "chat_id": chat_id,
            "text": text,
            "reply_markup": {"inline_keyboard": [[
                {"text": "✅ Send", "callback_data": f"send:{draft_id}"},
                {"text": "❌ Cancel", "callback_data": f"cancel:{draft_id}"},
            ]]},
        },
    )
    
@app.post("/webhook")
async def telegram_webhook(request: Request, background: BackgroundTasks):

    cb = update.get("callback_query")
    if cb:
        action, draft_id = cb["data"].split(":", 1)
        chat_id = cb["message"]["chat"]["id"]
        raw = await env.DRAFTS.get(draft_id)

        if not raw:
            reply = "That draft expired."
        elif action == "send":
            token_info = json.loads(env.TOKEN_JSON)
            access_token = await get_access_token(token_info)
            await gcall(f"https://gmail.googleapis.com/gmail/v1/users/me/messages/send", access_token, method="POST", body=json.loads(raw))
            reply = "Sent ✅"
        else:
            reply = "Cancelled."
        await env.DRAFTS.delete(draft_id)

        # stop the button's loading spinner
        await http_client.post(
            f"{TELEGRAM_API_URL}/answerCallbackQuery",
            json={"callback_query_id": cb["id"]},
        )
        
        await send_telegram_message(chat_id, reply)
        
        
    return {"status": "ok"}

@app.get("/", response_class=HTMLResponse)
async def home():
    return """
    <h1>my-ai-workflow</h1>
    <p>A personal Telegram assistant for Google Classroom, Calendar and Gmail.</p>
    <a href="/privacy">Privacy Policy</a>
    """

@app.get("/privacy", response_class=HTMLResponse)
async def privacy():
    return f"""
    <h1>Privacy Policy</h1>
    <p>This is a personal app used only by its developer.</p>
    <p>It accesses Google Classroom, Calendar and Gmail data to answer requests
    and perform actions through a Telegram bot.</p>
    <p>Data needed for a request may be processed by Telegram, Cloudflare and
    Google's Gemini API. It is not sold or used for advertising.</p>
    <p>Access can be revoked anytime in your Google Account settings.</p>
    """
@app.on_event("shutdown")
async def shutdown_event():
    """Clean up the HTTP client session when the server stops."""
    await http_client.aclose()
    
    