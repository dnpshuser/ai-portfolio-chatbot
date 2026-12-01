import asyncio
from collections import Counter
import json
import math
import re
from qdrant_client.http import models

from backend.clients import ServiceContainer
from backend.schemas import ChatMessage


CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "behavioral": ("star ", "disagreement", "conflict", "outage", "mistake", "tell me about a time"),
    "faq": ("location", "relocate", "wfo", "remote", "college", "graduat", "notice period"),
}


def infer_category(query: str) -> str | None:
    """Applies metadata pre-filter only when unambiguous intent matches."""
    q_lower = query.lower()
    for category, triggers in CATEGORY_KEYWORDS.items():
        if any(t in q_lower for t in triggers):
            return category
    return None


def resolve_candidate_pronouns(query: str) -> str:
    """Deterministically replaces third-person candidate pronouns with Sunny Kumar in 0ms."""
    resolved = re.sub(r"\bhis\b", "Sunny Kumar's", query, flags=re.IGNORECASE)
    resolved = re.sub(r"\b(he|him)\b", "Sunny Kumar", resolved, flags=re.IGNORECASE)
    return resolved


class HybridRetriever:
    """Query Rewriter + Qdrant Dense + BM25 RRF + Single-Batch Listwise Reranker."""

    def __init__(self, services: ServiceContainer) -> None:
        self.services = services
        self.settings = services.settings

    async def embed_query(self, text: str) -> list[float]:
        resp = await self.services.ai.embeddings.create(
            model=self.settings.embed_model, input=[text]
        )
        return resp.data[0].embedding

    async def rewrite_query(self, query: str, history: list[ChatMessage]) -> str:
        """Resolves third-person pronouns on Turn 1 in 0ms; uses LLM only for multi-turn follow-ups."""
        if not history:
            return resolve_candidate_pronouns(query)
        hist_text = "\n".join(f"{m.role.upper()}: {m.content}" for m in history[-4:])
        resp = await self.services.ai.chat.completions.create(
            model=self.settings.llm_model,
            temperature=0.0,
            max_tokens=100,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You resolve conversational references in Sunny Kumar's portfolio chatbot. "
                        "Replace 'he', 'him', or 'his' with 'Sunny Kumar'. "
                        "If the user's message is already self-contained and understandable without History, "
                        "return it directly (with 'Sunny Kumar' substituted for third-person pronouns). "
                        "Only incorporate History when needed to resolve follow-up references. Output ONLY the query."
                    ),
                },
                {"role": "user", "content": f"History:\n{hist_text}\n\nUser message: {query}"},
            ],
        )
        return (resp.choices[0].message.content or query).strip()

    @staticmethod
    def _tokenize(text: str) -> list[str]:
        raw_tokens = re.findall(r"[a-z0-9+#]+", text.lower())
        normalized: list[str] = []
        for tok in raw_tokens:
            if tok.endswith("ships") and len(tok) > 6:
                tok = tok[:-5]
            elif tok.endswith("ship") and len(tok) > 5:
                tok = tok[:-4]
            elif tok.endswith("s") and len(tok) > 3 and not tok.endswith("ss"):
                tok = tok[:-1]
            normalized.append(tok)
        return normalized

    def _bm25_search(
        self, query: str, category: str | None, top_k: int = 10, k1: float = 1.5, b: float = 0.75
    ) -> list[dict]:
        corpus = [
            doc
            for doc in self.services.bm25_corpus
            if category is None or doc.get("category") == category
        ]
        if not corpus:
            return []

        tokenized = [self._tokenize(d["text"]) for d in corpus]
        tf_maps = [Counter(t) for t in tokenized]
        n_docs = len(corpus)
        avgdl = sum(len(t) for t in tokenized) / max(n_docs, 1)

        df: Counter[str] = Counter()
        for tokens in tokenized:
            for term in set(tokens):
                df[term] += 1

        q_tokens = self._tokenize(query)
        scored: list[tuple[float, dict]] = []
        for doc, tokens, tf_map in zip(corpus, tokenized, tf_maps):
            score = 0.0
            doc_len = len(tokens)
            for term in q_tokens:
                if term not in tf_map:
                    continue
                freq = tf_map[term]
                idf = math.log((n_docs - df[term] + 0.5) / (df[term] + 0.5) + 1.0)
                denom = freq + k1 * (1.0 - b + b * (doc_len / max(avgdl, 1.0)))
                score += idf * ((freq * (k1 + 1.0)) / denom)
            if score > 0:
                scored.append((score, doc))

        scored.sort(key=lambda x: x[0], reverse=True)
        return [doc for _, doc in scored[:top_k]]

    async def _dense_search(
        self, query_vec: list[float], category: str | None, top_k: int = 10
    ) -> list[dict]:
        q_filter = None
        if category:
            q_filter = models.Filter(
                must=[
                    models.FieldCondition(
                        key="category", match=models.MatchValue(value=category)
                    )
                ]
            )
        hits = await self.services.qdrant.query_points(
            collection_name=self.settings.qdrant_collection,
            query=query_vec,
            query_filter=q_filter,
            limit=top_k,
            with_payload=True,
        )
        return [point.payload for point in hits.points if point.payload]

    async def hybrid_search(
        self, query: str, query_vec: list[float], category: str | None, rrf_k: int = 60
    ) -> list[dict]:
        dense_hits = await self._dense_search(query_vec, category, top_k=10)
        sparse_hits = self._bm25_search(query, category, top_k=10)

        if not dense_hits and not sparse_hits and category is not None:
            dense_hits = await self._dense_search(query_vec, None, top_k=10)
            sparse_hits = self._bm25_search(query, None, top_k=10)

        scores: dict[str, float] = {}
        records: dict[str, dict] = {}
        for ranking in (dense_hits, sparse_hits):
            for rank, item in enumerate(ranking, start=1):
                cid = item["child_id"]
                records[cid] = item
                scores[cid] = scores.get(cid, 0.0) + (1.0 / (rrf_k + rank))

        ranked_ids = sorted(scores.keys(), key=lambda k: scores[k], reverse=True)[:10]
        return [records[cid] for cid in ranked_ids]

    async def listwise_rerank(self, query: str, candidates: list[dict]) -> list[dict]:
        """Scores top-10 candidates in ONE batched JSON call; falls back to RRF on timeout."""
        if not candidates:
            return []
        numbered = "\n".join(
            f"[{i}] ({c['title']}): {c['text']}" for i, c in enumerate(candidates)
        )
        try:
            resp = await asyncio.wait_for(
                self.services.ai.chat.completions.create(
                    model=self.settings.llm_model,
                    temperature=0.0,
                    response_format={"type": "json_object"},
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "Score each candidate chunk from 0 (completely unrelated) to 10 (directly answers Query). "
                                "Treat 'Sunny Kumar', 'he', 'his', and 'you' as the same person. "
                                "Match synonyms generously: 'internship' <-> 'intern', 'left job / quit / gap' <-> 'sabbatical / stepped away'. "
                                "Only score 0-2 if the asked technology, company, or degree is completely absent. "
                                'Return JSON only: {"scores": [{"index": <int>, "score": <int>}]}'
                            ),
                        },
                        {
                            "role": "user",
                            "content": f"Query: {query}\n\nCandidates:\n{numbered}",
                        },
                    ],
                ),
                timeout=3.0,
            )
            raw_scores = json.loads(resp.choices[0].message.content or "{}").get("scores", [])
            score_map = {item["index"]: int(item["score"]) for item in raw_scores}

            kept = [
                {**cand, "rerank_score": score_map.get(idx, 0)}
                for idx, cand in enumerate(candidates)
                if score_map.get(idx, 0) >= 3
            ]
            kept.sort(key=lambda x: x["rerank_score"], reverse=True)
            return kept[:3]
        except Exception:
            return [{**cand, "rerank_score": 5} for cand in candidates[:3]]

    async def resolve_parents(self, winning_children: list[dict]) -> list[dict]:
        """Deduplicates parent_ids (max 3) and fetches full parent sections from Redis or JSON."""
        ordered_parents: list[tuple[str, int]] = []
        seen: set[str] = set()
        for child in winning_children:
            pid = child["parent_id"]
            if pid not in seen:
                seen.add(pid)
                ordered_parents.append((pid, child.get("rerank_score", 5)))

        resolved: list[dict] = []
        for pid, score in ordered_parents[:3]:
            parent_doc = None
            if self.services.redis:
                parent_doc = await self.services.redis.get_json(pid)
            if not parent_doc:
                parent_doc = self.services.parents_fallback.get(pid)
            if parent_doc:
                resolved.append({**parent_doc, "rerank_score": score})
        return resolved