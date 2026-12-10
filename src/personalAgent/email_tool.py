import json
from workers import env
from shared.utils import get_access_token, gcall, _extract_body
from urllib.parse import urlencode

BASE = "https://gmail.googleapis.com/gmail/v1/users/me"


async def email() -> dict | None:
    token_info = json.loads(env.TOKEN_JSON)
    access_token = await get_access_token(token_info)

    params = urlencode({"labelIds": "INBOX", "maxResults": 1})
    listing = await gcall(f"{BASE}/messages?{params}", access_token)
    messages = listing.get("messages", [])

    if not messages:
        return None

    msg = await gcall(f"{BASE}/messages/{messages[0]['id']}?format=full", access_token)

    headers = {h["name"]: h["value"] for h in msg["payload"]["headers"]}

    return {
        "from": headers.get("From"),
        "subject": headers.get("Subject"),
        "date": headers.get("Date"),
        "snippet": msg.get("snippet"),
        "body": _extract_body(msg["payload"]),
    }


import base64
from email.message import EmailMessage

# async def send_email(
#     to: str,
#     subject: str,
#     body: str,
#     thread_id: str | None = None,
#     in_reply_to: str | None = None,
# ) -> dict:
#     token_info = json.loads(env.TOKEN_JSON)
#     access_token = await get_access_token(token_info)

#     msg = EmailMessage()
#     msg["To"] = to
#     msg["Subject"] = subject
#     if in_reply_to:
#         msg["In-Reply-To"] = in_reply_to
#         msg["References"] = in_reply_to
#     msg.set_content(body)

#     raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
#     payload = {"raw": raw}
#     if thread_id:
#         payload["threadId"] = thread_id

#     sent = await gcall(
#         f"{BASE}/messages/send", access_token, method="POST", body=payload
#     )
#     return {"id": sent.get("id"), "threadId": sent.get("threadId")}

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
