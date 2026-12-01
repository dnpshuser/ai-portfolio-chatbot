import json
import math
import time
from backend.clients import ServiceContainer

CACHE_KEY = "semantic_cache:entries"
SIMILARITY_THRESHOLD = 0.96
TTL_SECONDS = 7 * 86400
MAX_ENTRIES = 200


def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


class SemanticCacheService:
    """7-day TTL semantic cache backed by Upstash Redis with local JSON fallback."""

    def __init__(self, services: ServiceContainer) -> None:
        self.services = services
        self.local_path = services.settings.data_path / "semantic_cache.json"

    async def _load_entries(self) -> list[dict]:
        now = time.time()
        entries: list[dict] = []
        if self.services.redis:
            remote = await self.services.redis.get_json(CACHE_KEY)
            if isinstance(remote, list):
                entries = remote
        if not entries and self.local_path.exists():
            entries = json.loads(self.local_path.read_text(encoding="utf-8"))
        return [e for e in entries if e.get("expires_at", 0) > now]

    async def _save_entries(self, entries: list[dict]) -> None:
        trimmed = entries[-MAX_ENTRIES:]
        self.local_path.parent.mkdir(parents=True, exist_ok=True)
        self.local_path.write_text(json.dumps(trimmed), encoding="utf-8")
        if self.services.redis:
            await self.services.redis.set_json(CACHE_KEY, trimmed, ttl_sec=TTL_SECONDS)

    async def lookup(self, query_vec: list[float]) -> tuple[dict | None, float]:
        entries = await self._load_entries()
        best_score = 0.0
        best_hit: dict | None = None

        for entry in entries:
            score = cosine_similarity(query_vec, entry["embedding"])
            if score > best_score:
                best_score = score
                if score >= SIMILARITY_THRESHOLD:
                    best_hit = entry

        return best_hit, best_score

    async def store(
        self,
        query: str,
        query_vec: list[float],
        answer: str,
        sources: list[dict],
    ) -> None:
        entries = await self._load_entries()
        entries.append(
            {
                "query": query,
                "embedding": query_vec,
                "answer": answer,
                "sources": sources,
                "doc_ids": list({s["doc_id"] for s in sources}),
                "expires_at": time.time() + TTL_SECONDS,
            }
        )
        await self._save_entries(entries)