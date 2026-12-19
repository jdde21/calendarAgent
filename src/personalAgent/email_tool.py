import json
from workers import env
from shared.utils import get_access_token, gcall, _extract_body
from urllib.parse import urlencode
from datetime import datetime, timedelta, timezone
import asyncio

BASE = "https://gmail.googleapis.com/gmail/v1/users/me"
PH = timezone(timedelta(hours=8))

async def _fetch_email(msg_id: str, access_token: str) -> dict:
    msg = await gcall(f"{BASE}/messages/{msg_id}?format=full", access_token)
    headers = {h["name"]: h["value"] for h in msg["payload"]["headers"]}
    return {
        "from": headers.get("From"),
        "subject": headers.get("Subject"),
    }

async def read_email(date: str) -> dict | None:
    MAX_RESULTS = 5
    token_info = json.loads(env.TOKEN_JSON)
    access_token = await get_access_token(token_info)
    
    start = datetime.strptime(date, "%Y-%m-%d").replace(tzinfo=PH)
    end = start + timedelta(days=1)

    q = f"is:unread in:inbox after:{int(start.timestamp())} before:{int(end.timestamp())}"
    params = urlencode({"q": q, "maxResults": MAX_RESULTS})
    listing = await gcall(f"{BASE}/messages?{params}", access_token)
    messages = listing.get("messages", [])
    has_more = bool(listing.get("nextPageToken"))

    if not messages:
        return None

    emails = await asyncio.gather(*(_fetch_email(m["id"], access_token) for m in messages))
    return {"emails": emails, "has_more": has_more}


import uuid, json
async def send_email(to: str, subject: str, body: str) -> dict:
    draft_id = uuid.uuid4().hex[:12]
    await env.DRAFTS.put(
        draft_id,
        json.dumps({"to": to, "subject": subject, "body": body}),
        expirationTtl=600,
    )

    return {
        "type": "confirmation_required",
        "action": "send_email",
        "draft_id": draft_id,
        "draft": {"to": to, "subject": subject, "body": body},
    }

