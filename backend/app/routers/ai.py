import asyncio
import json
import logging

import httpx
from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse, Response, StreamingResponse

from ..core.config import get_settings
from ..core.rate_limit import SlidingWindowLimiter, limit_requests
from ..schemas import ChatPayload

router = APIRouter()
logger = logging.getLogger(__name__)

# 对客户端统一返回脱敏文案；真实原因只写服务端日志，避免暴露上游服务与证书细节
GENERIC_AI_ERROR = "AI 服务暂时不可用，请稍后重试。"

# AI 接口直接消耗上游额度：按来源限流，正常对话远低于该频率，脚本刷则会被挡住
chat_limiter = SlidingWindowLimiter(max_events=15, window_seconds=60)

# 单次请求所有消息的总字符上限（正常带整篇文章上下文也只有几万字符）
MAX_TOTAL_CHARS = 400_000

# 本地代理/VPN 可能间歇性拦截 TLS，导致证书校验随机失败；连接失败时短暂重试
UPSTREAM_RETRY_ATTEMPTS = 6
UPSTREAM_RETRY_DELAY = 0.4
RETRYABLE_STATUS_CODES = {502, 503, 504}


def error_response(status_code: int, message: str) -> JSONResponse:
    # 与旧 Node 版代理一致的错误格式 { error: { message } }
    return JSONResponse(status_code=status_code, content={"error": {"message": message}})


@router.post("/chat", dependencies=[Depends(limit_requests(chat_limiter, "ai-chat"))])
async def chat(payload: ChatPayload):
    messages = [{"role": m.role, "content": m.content} for m in payload.messages]
    if not messages:
        return error_response(400, "请求内容为空。")

    total_chars = sum(len(message["content"]) for message in messages)
    if total_chars > MAX_TOTAL_CHARS:
        return error_response(400, "请求内容过长，请缩短后重试。")

    settings = get_settings()
    if not settings.longcat_api_key:
        logger.warning("AI upstream is not configured: missing API key")
        return error_response(500, "AI 服务未配置，请联系管理员。")

    request_body = {
        "model": settings.longcat_model,
        "stream": True,
        "temperature": 0.7,
        "messages": messages,
    }

    client: httpx.AsyncClient | None = None
    upstream: httpx.Response | None = None

    for attempt in range(1, UPSTREAM_RETRY_ATTEMPTS + 1):
        client = httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0))
        request = client.build_request(
            "POST",
            settings.longcat_chat_url,
            json=request_body,
            headers={"Authorization": f"Bearer {settings.longcat_api_key}"},
        )

        try:
            upstream = await client.send(request, stream=True)
        except httpx.HTTPError as exc:
            await client.aclose()
            # 真实异常（如证书校验失败、连接超时）只进服务端日志
            logger.warning(
                "AI upstream connection failed (attempt %s/%s): %s",
                attempt,
                UPSTREAM_RETRY_ATTEMPTS,
                exc,
            )
            if attempt < UPSTREAM_RETRY_ATTEMPTS:
                await asyncio.sleep(UPSTREAM_RETRY_DELAY * attempt)
                continue
            return error_response(502, GENERIC_AI_ERROR)

        if upstream.status_code in RETRYABLE_STATUS_CODES and attempt < UPSTREAM_RETRY_ATTEMPTS:
            await upstream.aclose()
            await client.aclose()
            logger.warning(
                "AI upstream returned %s (attempt %s/%s), retrying",
                upstream.status_code,
                attempt,
                UPSTREAM_RETRY_ATTEMPTS,
            )
            await asyncio.sleep(UPSTREAM_RETRY_DELAY * attempt)
            continue

        break

    if client is None or upstream is None:
        return error_response(502, GENERIC_AI_ERROR)

    if upstream.status_code != 200:
        raw = await upstream.aread()
        await upstream.aclose()
        await client.aclose()
        logger.warning(
            "AI upstream returned status %s: %s",
            upstream.status_code,
            raw[:500],
        )
        return error_response(502, GENERIC_AI_ERROR)

    content_type = upstream.headers.get("content-type", "")

    if "text/event-stream" not in content_type:
        body = await upstream.aread()
        await upstream.aclose()
        await client.aclose()

        # 上游返回 JSON 错误时同样脱敏，避免把服务名、模型名透传给浏览器
        try:
            payload = json.loads(body)
        except Exception:
            payload = None

        if isinstance(payload, dict) and payload.get("error"):
            logger.warning("AI upstream error payload: %s", body[:500])
            return error_response(502, GENERIC_AI_ERROR)

        return Response(
            content=body,
            media_type=content_type or "application/json; charset=utf-8",
        )

    async def stream():
        try:
            async for chunk in upstream.aiter_raw():
                yield chunk
        finally:
            await upstream.aclose()
            await client.aclose()

    return StreamingResponse(
        stream(),
        media_type="text/event-stream; charset=utf-8",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )
