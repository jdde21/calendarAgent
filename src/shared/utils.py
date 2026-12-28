import json
from urllib.parse import urlencode
import base64
from js import fetch, Object
from pyodide.ffi import to_js
import hashlib
from workers import env

async def get_access_token(token_info: dict) -> str:
    resp = await fetch(
        token_info.get("token_uri", "https://oauth2.googleapis.com/token"),
        _opts(
            method="POST",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            body=urlencode(
                {
                    "client_id": token_info["client_id"],
                    "client_secret": token_info["client_secret"],
                    "refresh_token": token_info["refresh_token"],
                    "grant_type": "refresh_token",
                }
            ),
        ),
    )
    data = json.loads(await resp.text())
    if "access_token" not in data:
        raise RuntimeError(f"Token refresh failed: {data}")
    return data["access_token"]


def _opts(**kw):
    # convert a Python dict into a plain JS object for fetch
    return to_js(kw, dict_converter=Object.fromEntries)


async def gcall(
    url: str, access_token: str, method: str | None = "GET", body: str | None = None
) -> dict:
    headers = {"Authorization": f"Bearer {access_token}"}
    opts = {"method": method, "headers": headers}

    if body is not None:
        headers["Content-Type"] = "application/json"
        opts["body"] = json.dumps(body)

    resp = await fetch(url, _opts(**opts))
    text = await resp.text()
    return json.loads(text)


async def list_submissions(course_id: str, access_token: str, BASE: str) -> list:
    params = urlencode({"userId": "me", "pageSize": 100})
    url = f"{BASE}/courses/{course_id}/courseWork/-/studentSubmissions?{params}"
    data = await gcall(url, access_token)
    return data.get("studentSubmissions", [])


def _decode_b64url(data: str) -> str:
    # Gmail omits padding, so add it back before decoding
    padded = data + "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(padded).decode("utf-8", errors="replace")


def _extract_body(payload: dict) -> str:
    # Find the text/plain body in simple or multipart messages
    if payload.get("mimeType") == "text/plain" and payload.get("body", {}).get("data"):
        return _decode_b64url(payload["body"]["data"])
    for part in payload.get("parts", []):
        body = _extract_body(part)
        if body:
            return body
    return ""

import json
import httpx

BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"


"""
the following classes and objects were made to replicate openai's sdk. this was done since openai's sdk 
was too much for cloudflare worker's cpu

replaced the following:
from openai import (AsyncOpenAI)
client = AsyncOpenAI(
    api_key=api_key,
    base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
    timeout=60.0,
    max_retries=1,
)

"""
class _Obj:
    """Dict wrapper with attribute access; missing keys return None (like the SDK)."""

    def __init__(self, data: dict):
        self._data = data

    def __getattr__(self, name):
        v = self._data.get(name)
        return _wrap(v)

    def model_dump(self, **_):
        return self._data


def _wrap(v):
    if isinstance(v, dict):
        return _Obj(v)
    if isinstance(v, list):
        return [_wrap(i) for i in v]
    return v

def _unwrap(v):
    if isinstance(v, _Obj):
        return _unwrap(v._data)
    if isinstance(v, dict):
        return {k: _unwrap(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_unwrap(i) for i in v]
    return v

class _Completions:
    def __init__(self, client):
        self._client = client

    async def create(self, **kwargs):
        r = await self._client._http.post(
            f"{BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {self._client._api_key}"},
            json=_unwrap(kwargs),
        )
        if r.status_code >= 400:
            raise RuntimeError(f"Gemini API error {r.status_code}: {r.text[:500]}")
        return _wrap(r.json())


class _Chat:
    def __init__(self, client):
        self.completions = _Completions(client)

class _Embeddings:
    def __init__(self, client):
        self._client = client

    async def create(self, **kwargs):
        r = await self._client._http.post(
            f"{BASE_URL}/embeddings",
            headers={"Authorization": f"Bearer {self._client._api_key}"},
            json=_unwrap(kwargs),
        )
        if r.status_code >= 400:
            raise RuntimeError(f"Gemini API error {r.status_code}: {r.text[:500]}")
        return _wrap(r.json())
    
class GeminiClient:
    def __init__(self, api_key: str):
        self._api_key = api_key
        self._http = httpx.AsyncClient(timeout=60.0)
        self.chat = _Chat(self)
        self.embeddings = _Embeddings(self)


def get_client(api_key: str) -> GeminiClient:
    return GeminiClient(api_key)


"""
the following functions are for RAG
"""

def js(x):
    return to_js(x, dict_converter=Object.fromEntries)

async def embed(client, texts):
    res = await client.embeddings.create(
        model="gemini-embedding-2", input=texts, dimensions=768
    )
    return [d.embedding for d in res.data]

def chunk(text, size=1200, overlap=200):
    return [text[i:i + size] for i in range(0, len(text), size - overlap)]

def to_namespace(filename):
    # Vectorize namespaces are limited to 64 bytes
    if len(filename.encode()) <= 64:
        return filename
    return hashlib.sha256(filename.encode()).hexdigest()

async def ingest(client, filename, text):
    if not text.strip():
        return 0
    namespace = to_namespace(filename)
    prefix = hashlib.sha256(namespace.encode()).hexdigest()[:32]

    chunks = chunk(text)
    for start in range(0, len(chunks), 50):
        batch = chunks[start:start + 50]
        vectors = await embed(client, batch)
        await env.VECTORIZE.upsert(js([
            {"id": f"{prefix}:{start + i}", "values": v,
             "namespace": namespace,
             "metadata": {"text": t, "filename": filename}}
            for i, (t, v) in enumerate(zip(batch, vectors))
        ]))
    return len(chunks)

async def retrieve(question, filename=None):
    GOOGLE_API_KEY = getattr(env, "GOOGLE_API_KEY", None)
    client = get_client(GOOGLE_API_KEY)
    [vector] = await embed(client, [question])

    options = {"topK": 5, "returnMetadata": "all"}
    if filename:  # without a filename, search all files
        options["namespace"] = to_namespace(filename)

    res = await env.VECTORIZE.query(js(vector), js(options))
    context = ""
    for match in res.to_py()["matches"]:
        context += match["metadata"]["text"] + "\n\n---\n\n"

    return context
