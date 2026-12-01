import json
import os
from pathlib import Path
import re
import time
import uuid
import httpx
from openai import OpenAI, RateLimitError
from qdrant_client import QdrantClient
from qdrant_client.http import models

from ingestion.parser import ChildChunk, ParsedDocument

EMBED_MODEL = "gemini-embedding-001"
VECTOR_DIM = 3072
EMBED_BATCH_SIZE = 15
SECONDS_PER_ITEM = 0.72  # Keeps throughput ~83 items/min (safely under 100/min free-tier cap)


class IngestionStorage:
    """Manages Qdrant (Cloud or Local) and Upstash Redis / Local JSON snapshots."""

    def __init__(self) -> None:
        self.data_dir = Path(os.getenv("LOCAL_DATA_DIR", "./data"))
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.collection_name = os.getenv("QDRANT_COLLECTION", "portfolio_kb")

        self.ai_client = OpenAI(
            api_key=os.environ["GEMINI_API_KEY"],
            base_url="https://generativelanguage.googleapis.com/v1beta/openai/",
        )

        qdrant_url = os.getenv("QDRANT_URL", "").strip()
        qdrant_key = os.getenv("QDRANT_API_KEY", "").strip()
        if qdrant_url:
            self.qdrant = QdrantClient(url=qdrant_url, api_key=qdrant_key or None)
        else:
            self.qdrant = QdrantClient(path=str(self.data_dir / "qdrant_local"))

        self.redis_url = os.getenv("UPSTASH_REDIS_REST_URL", "").strip().rstrip("/")
        self.redis_token = os.getenv("UPSTASH_REDIS_REST_TOKEN", "").strip()

    def ensure_collection(self) -> None:
        collections = [c.name for c in self.qdrant.get_collections().collections]
        if self.collection_name not in collections:
            self.qdrant.create_collection(
                collection_name=self.collection_name,
                vectors_config=models.VectorParams(
                    size=VECTOR_DIM, distance=models.Distance.COSINE
                ),
            )
        for field in ("doc_id", "category", "parent_id"):
            self.qdrant.create_payload_index(
                collection_name=self.collection_name,
                field_name=field,
                field_schema=models.PayloadSchemaType.KEYWORD,
            )

    def _embed_batch_with_retry(self, batch: list[str], max_retries: int = 5) -> list[list[float]]:
        for attempt in range(1, max_retries + 1):
            try:
                resp = self.ai_client.embeddings.create(model=EMBED_MODEL, input=batch)
                ordered = sorted(
                    enumerate(resp.data),
                    key=lambda pair: pair[1].index if pair[1].index is not None else pair[0],
                )
                # Pace subsequent calls so sustained ingestion stays under 100 items/min
                time.sleep(len(batch) * SECONDS_PER_ITEM)
                return [item.embedding for _, item in ordered]
            except RateLimitError as exc:
                if attempt == max_retries:
                    raise
                match = re.search(r"retry in (\d+(?:\.\d+)?)s", str(exc), re.IGNORECASE)
                wait_sec = float(match.group(1)) + 2.0 if match else 45.0
                print(f"  [RATE LIMIT] Free-tier 100/min quota hit. Waiting {wait_sec:.1f}s before retry {attempt}/{max_retries}...")
                time.sleep(wait_sec)
        return []

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        all_embeddings: list[list[float]] = []
        for start in range(0, len(texts), EMBED_BATCH_SIZE):
            batch = texts[start : start + EMBED_BATCH_SIZE]
            all_embeddings.extend(self._embed_batch_with_retry(batch))
        return all_embeddings

    def delete_doc_vectors(self, doc_id: str) -> None:
        self.qdrant.delete(
            collection_name=self.collection_name,
            points_selector=models.FilterSelector(
                filter=models.Filter(
                    must=[
                        models.FieldCondition(
                            key="doc_id", match=models.MatchValue(value=doc_id)
                        )
                    ]
                )
            ),
        )

    def upsert_document(self, doc: ParsedDocument) -> int:
        self.delete_doc_vectors(doc.doc_id)
        all_children: list[ChildChunk] = [
            child for parent in doc.parents for child in parent.children
        ]
        if not all_children:
            return 0

        vectors = self.embed_texts([c.text for c in all_children])
        points = [
            models.PointStruct(
                id=str(uuid.uuid5(uuid.NAMESPACE_DNS, child.child_id)),
                vector=vec,
                payload={
                    "child_id": child.child_id,
                    "parent_id": child.parent_id,
                    "doc_id": child.doc_id,
                    "title": child.title,
                    "category": child.category,
                    "text": child.text,
                },
            )
            for child, vec in zip(all_children, vectors)
        ]
        self.qdrant.upsert(collection_name=self.collection_name, points=points)
        return len(points)

    def sync_kv_and_snapshots(
        self,
        all_docs: list[ParsedDocument],
        changed_doc_ids: set[str],
    ) -> None:
        """Persists parent KV records and BM25 corpus locally and to Upstash Redis."""
        parents_map: dict[str, dict] = {}
        bm25_corpus: list[dict] = []

        for doc in all_docs:
            for parent in doc.parents:
                parents_map[parent.parent_id] = {
                    "parent_id": parent.parent_id,
                    "doc_id": parent.doc_id,
                    "title": parent.title,
                    "section_heading": parent.section_heading,
                    "category": parent.category,
                    "tech_stack": parent.tech_stack,
                    "timeframe": parent.timeframe,
                    "text": parent.text,
                }
                for child in parent.children:
                    bm25_corpus.append(
                        {
                            "child_id": child.child_id,
                            "parent_id": child.parent_id,
                            "doc_id": child.doc_id,
                            "title": child.title,
                            "category": child.category,
                            "text": child.text,
                        }
                    )

        (self.data_dir / "parents_snapshot.json").write_text(
            json.dumps(parents_map, indent=2), encoding="utf-8"
        )
        (self.data_dir / "bm25_corpus.json").write_text(
            json.dumps(bm25_corpus, indent=2), encoding="utf-8"
        )

        local_cache_path = self.data_dir / "semantic_cache.json"
        if local_cache_path.exists() and changed_doc_ids:
            entries = json.loads(local_cache_path.read_text(encoding="utf-8"))
            filtered = [
                e for e in entries if not (set(e.get("doc_ids", [])) & changed_doc_ids)
            ]
            local_cache_path.write_text(json.dumps(filtered, indent=2), encoding="utf-8")

        if self.redis_url and self.redis_token:
            self._push_to_upstash(parents_map, changed_doc_ids)

    def _push_to_upstash(
        self, parents_map: dict[str, dict], changed_doc_ids: set[str]
    ) -> None:
        headers = {"Authorization": f"Bearer {self.redis_token}"}
        commands: list[list[str]] = [
            ["SET", pid, json.dumps(record)] for pid, record in parents_map.items()
        ]
        if changed_doc_ids:
            commands.append(["DEL", "semantic_cache:entries"])
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                f"{self.redis_url}/pipeline", headers=headers, json=commands
            )
            resp.raise_for_status()