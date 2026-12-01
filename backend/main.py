from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from openai import RateLimitError

from backend.clients import ServiceContainer
from backend.config import get_settings
from backend.generator import StreamingRAGOrchestrator, format_sse
from backend.rate_limiter import IPRateLimiter
from backend.schemas import ChatStreamRequest

settings = get_settings()
services = ServiceContainer(settings)
rate_limiter = IPRateLimiter(services)
orchestrator = StreamingRAGOrchestrator(services)

app = FastAPI(title="AI Portfolio RAG API", version="1.0.0")

allowed_origins = [
    origin.strip()
    for origin in settings.frontend_origin.split(",")
    if origin.strip()
] + ["http://localhost:3000", "http://localhost:5500", "http://127.0.0.1:5500"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(set(allowed_origins)),
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)


@app.get("/health")
async def health_check() -> dict:
    doc_ids = {item["doc_id"] for item in services.bm25_corpus}
    return {
        "status": "ok",
        "docs_indexed": len(doc_ids),
        "vectors_indexed": len(services.bm25_corpus),
    }


@app.post("/api/chat/stream")
async def chat_stream(request: Request, payload: ChatStreamRequest) -> StreamingResponse:
    forwarded = request.headers.get("x-forwarded-for")
    client_ip = (
        forwarded.split(",")[0].strip()
        if forwarded
        else (request.client.host if request.client else "unknown")
    )

    allowed, retry_after = await rate_limiter.check(client_ip)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded. Try again in {retry_after} seconds.",
            headers={"Retry-After": str(retry_after)},
        )

    async def safe_event_stream():
        try:
            async for event_str in orchestrator.stream_response(payload):
                yield event_str
        except RateLimitError:
            yield format_sse(
                "error",
                {
                    "code": "UPSTREAM_RATE_LIMITED",
                    "message": "AI provider free-tier quota temporarily reached. Please retry shortly.",
                },
            )
        except Exception as exc:
            yield format_sse(
                "error",
                {"code": "PIPELINE_ERROR", "message": f"Unexpected error: {str(exc)[:120]}"},
            )

    return StreamingResponse(safe_event_stream(), media_type="text/event-stream")