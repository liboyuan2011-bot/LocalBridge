from __future__ import annotations

import asyncio
import base64
import hashlib
import os
import time
from dataclasses import dataclass
from typing import Any

import httpx
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware


UPSTREAM = os.getenv("DANDANPLAY_UPSTREAM", "https://api.dandanplay.net").rstrip("/")
APP_ID = os.getenv("DANDANPLAY_APP_ID", "")
APP_SECRET = os.getenv("DANDANPLAY_APP_SECRET", "")
CACHE_TTL = int(os.getenv("CACHE_TTL_SECONDS", "10800"))
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "20"))


@dataclass
class CachedResponse:
    expires_at: float
    status_code: int
    content: bytes
    content_type: str


cache: dict[str, CachedResponse] = {}
cache_lock = asyncio.Lock()

app = FastAPI(title="Vivid Player dandanplay API Proxy", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


def signed_headers(path: str) -> dict[str, str]:
    if not APP_ID or not APP_SECRET:
        raise HTTPException(
            status_code=503,
            detail="服务端尚未配置 DANDANPLAY_APP_ID 和 DANDANPLAY_APP_SECRET",
        )
    timestamp = str(int(time.time()))
    payload = f"{APP_ID}{timestamp}{path.lower()}{APP_SECRET}".encode("utf-8")
    signature = base64.b64encode(hashlib.sha256(payload).digest()).decode("ascii")
    return {
        "X-AppId": APP_ID,
        "X-Timestamp": timestamp,
        "X-Signature": signature,
        "Accept": "application/json",
        "User-Agent": "vivid-dandanplay-proxy/1.0",
    }


def allowed(method: str, path: str) -> bool:
    if method == "GET":
        return path.startswith(("/api/v2/comment/", "/api/v2/search/", "/api/v2/bangumi/"))
    return method == "POST" and path in {"/api/v2/match", "/api/v2/match/batch"}


async def proxy(request: Request, upstream_path: str) -> Response:
    method = request.method.upper()
    if not allowed(method, upstream_path):
        raise HTTPException(status_code=404, detail="此代理未开放该接口")

    query = request.url.query
    cache_key = f"{upstream_path}?{query}"
    if method == "GET":
        async with cache_lock:
            item = cache.get(cache_key)
            if item and item.expires_at > time.monotonic():
                return Response(
                    item.content,
                    status_code=item.status_code,
                    media_type=item.content_type,
                    headers={"X-Cache": "HIT"},
                )
            if item:
                cache.pop(cache_key, None)

    url = f"{UPSTREAM}{upstream_path}"
    body = await request.body()
    headers = signed_headers(upstream_path)
    if request.headers.get("content-type"):
        headers["Content-Type"] = request.headers["content-type"]

    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=True) as client:
            result = await client.request(method, url, params=request.query_params, content=body, headers=headers)
    except httpx.TimeoutException as exc:
        raise HTTPException(status_code=504, detail="弹弹play 上游响应超时") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"无法连接弹弹play 上游：{exc}") from exc

    content_type = result.headers.get("content-type", "application/json").split(";", 1)[0]
    response_headers = {"X-Cache": "MISS"}
    error_message = result.headers.get("x-error-message")
    if error_message:
        response_headers["X-Upstream-Error"] = error_message

    # 只缓存成功的 GET；业务错误即使使用 HTTP 200 也不缓存。
    should_cache = method == "GET" and result.status_code == 200
    if should_cache and "application/json" in content_type:
        try:
            data: Any = result.json()
            should_cache = not (isinstance(data, dict) and data.get("success") is False)
        except ValueError:
            should_cache = False
    if should_cache:
        async with cache_lock:
            cache[cache_key] = CachedResponse(
                time.monotonic() + CACHE_TTL, result.status_code, result.content, content_type
            )

    return Response(result.content, status_code=result.status_code, media_type=content_type, headers=response_headers)


@app.get("/")
async def root() -> dict[str, Any]:
    return {"name": app.title, "status": "ok", "configured": bool(APP_ID and APP_SECRET)}


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.api_route("/api/v2/{rest:path}", methods=["GET", "POST", "OPTIONS"])
async def api_proxy(rest: str, request: Request) -> Response:
    if request.method == "OPTIONS":
        return Response(status_code=204)
    return await proxy(request, f"/api/v2/{rest}")
