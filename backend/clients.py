import json
import httpx
from openai import AsyncOpenAI
from qdrant_client import AsyncQdrantClient

from backend.config import Settings


class UpstashRestClient:
    """Zero-SDK async REST client for Upstash Redis with silent failover."""

    def __init__(self, url: str, token: str) -> None:
        self.url = url.rstrip("/")
        self.headers = {"Authorization": f"Bearer {token}"}
        self.http = httpx.AsyncClient(timeout=3.0)

    async def pipeline(self, commands: list[list[str | int]]) -> list | None:
        try:
            resp = await self.http.post(
                f"{self.url}/pipeline", headers=self.headers, json=commands
            )
            resp.raise_for_status()
            return [item.get("result") for item in resp.json()]
        except Exception:
            return None

    async def get_json(self, key: str) -> dict | list | None:
        res = await self.pipeline([["GET", key]])
        if not res or res[0] is None:
            return None
        return json.loads(res[0])

    async def set_json(self, key: str, value: dict | list, ttl_sec: int | None = None) -> None:
        cmd: list[str | int] = ["SET", key, json.dumps(value)]
        if ttl_sec:
            cmd.extend(["EX", ttl_sec])
        await self.pipeline([cmd])


class ServiceContainer:
    """Holds singleton async clients and auto-reloading local RAM snapshots (<5MB total)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.ai = AsyncOpenAI(
            api_key=settings.gemini_api_key,
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        )
        if settings.qdrant_url.strip():
            self.qdrant = AsyncQdrantClient(
                url=settings.qdrant_url.strip(),
                api_key=settings.qdrant_api_key.strip() or None,
            )
        else:
            self.qdrant = AsyncQdrantClient(
                path=str(settings.data_path / "qdrant_local")
            )

        self.redis = (
            UpstashRestClient(
                settings.upstash_redis_rest_url, settings.upstash_redis_rest_token
            )
            if settings.has_upstash
            else None
        )

        self._bm25_mtime: float = -1.0
        self._bm25_cache: list[dict] = []
        self._parents_mtime: float = -1.0
        self._parents_cache: dict[str, dict] = {}

    @property
    def bm25_corpus(self) -> list[dict]:
        path = self.settings.data_path / "bm25_corpus.json"
        if not path.exists():
            return []
        mtime = path.stat().st_mtime
        if mtime != self._bm25_mtime:
            self._bm25_cache = json.loads(path.read_text(encoding="utf-8"))
            self._bm25_mtime = mtime
        return self._bm25_cache

    @property
    def parents_fallback(self) -> dict[str, dict]:
        path = self.settings.data_path / "parents_snapshot.json"
        if not path.exists():
            return {}
        mtime = path.stat().st_mtime
        if mtime != self._parents_mtime:
            self._parents_cache = json.loads(path.read_text(encoding="utf-8"))
            self._parents_mtime = mtime
        return self._parents_cache