import os
import httpx
from pydantic import BaseModel
from dotenv import load_dotenv
from fastapi import FastAPI, Request, HTTPException, Header, status, BackgroundTasks
from chatbot_gemini import chatbot
from workers import env
from classroom_tool import classroom
from calendar_tool import calendar
from email_tool import email

load_dotenv()

BOT_TOKEN = getattr(env, "BOT_TOKEN", None)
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
        response = await client.post(url, json=payload)
        return response.json()
    
async def handle_update(update: dict):
    user_text = update["message"]["text"]
    chat_id = update["message"]["chat"]["id"]
    try:
        response = await chatbot(user_text)
    except Exception:
        response = "Something went wrong, please try again."
    sent = await send_telegram_message(chat_id, response)
    print(f"Chat ID from message: {chat_id}")
    print(f"Message: {sent}")
    
@app.post("/webhook")
async def telegram_webhook(request: Request, background: BackgroundTasks):
    update = await request.json()
    
    if "message" in update:
       background.add_task(handle_update, update)
        
    return {"status": "ok"}

@app.get("/test")
async def test(request: Request):
    return await email() 

@app.on_event("shutdown")
async def shutdown_event():
    """Clean up the HTTP client session when the server stops."""
    await http_client.aclose()