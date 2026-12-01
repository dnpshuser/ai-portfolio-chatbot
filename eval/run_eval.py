import asyncio
import json
from pathlib import Path
import re
from dotenv import load_dotenv
from openai import AsyncOpenAI, RateLimitError

from backend.clients import ServiceContainer
from backend.config import get_settings
from backend.generator import REFUSAL_MESSAGE, StreamingRAGOrchestrator
from backend.schemas import ChatStreamRequest

PACING_DELAY_SEC = 13.0  # Keeps ~3 LLM calls/item safely under 15 RPM free-tier limit


def extract_retry_delay(exc: Exception, default: float = 45.0) -> float:
    match = re.search(r"retry in (\d+(?:\.\d+)?)s", str(exc), re.IGNORECASE)
    return float(match.group(1)) + 2.0 if match else default


def parse_json_safe(raw: str) -> dict:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip(), flags=re.IGNORECASE)
    return json.loads(cleaned or "{}")


async def judge_rag_triad(
    ai: AsyncOpenAI, model: str, query: str, sources: list[dict], answer: str, max_retries: int = 4
) -> dict:
    context_str = "\n\n".join(str(s) for s in sources)
    for attempt in range(1, max_retries + 1):
        try:
            resp = await ai.chat.completions.create(
                model=model,
                temperature=0.0,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": (
                            "Score the RAG output from 1 to 5 on context_relevance, faithfulness, and answer_relevance. "
                            'Return JSON only: {"context_relevance": <int>, "faithfulness": <int>, "answer_relevance": <int>}'
                        ),
                    },
                    {
                        "role": "user",
                        "content": f"Query: {query}\n\nRetrieved Sources:\n{context_str}\n\nAnswer:\n{answer}",
                    },
                ],
            )
            return parse_json_safe(resp.choices[0].message.content or "{}")
        except RateLimitError as exc:
            if attempt == max_retries:
                raise
            wait_sec = extract_retry_delay(exc)
            print(f"  [JUDGE RATE LIMIT] Waiting {wait_sec:.1f}s (retry {attempt}/{max_retries})...")
            await asyncio.sleep(wait_sec)
    return {}


async def run_single_query(
    orchestrator: StreamingRAGOrchestrator, query: str, max_retries: int = 4
) -> tuple[dict, str]:
    req = ChatStreamRequest(query=query, history=[])
    for attempt in range(1, max_retries + 1):
        try:
            trace_data: dict = {}
            tokens: list[str] = []
            async for raw_sse in orchestrator.stream_response(req):
                lines = raw_sse.strip().splitlines()
                ev = lines[0].replace("event:", "").strip()
                payload = json.loads(lines[1].replace("data:", "").strip())
                if ev == "trace":
                    trace_data = payload
                elif ev == "token":
                    tokens.append(payload["text"])
            return trace_data, "".join(tokens)
        except RateLimitError as exc:
            if attempt == max_retries:
                raise
            wait_sec = extract_retry_delay(exc)
            print(f"  [PIPELINE RATE LIMIT] Waiting {wait_sec:.1f}s (retry {attempt}/{max_retries})...")
            await asyncio.sleep(wait_sec)
    return {}, ""


async def run_benchmarks() -> None:
    load_dotenv()
    settings = get_settings()
    services = ServiceContainer(settings)
    orchestrator = StreamingRAGOrchestrator(services)

    dataset = json.loads(Path("eval/golden_dataset.json").read_text(encoding="utf-8"))
    triad_scores: list[dict] = []
    guardrail_passes = 0
    guardrail_total = 0

    for idx, item in enumerate(dataset):
        trace_data, answer = await run_single_query(orchestrator, item["query"])
        print(f"\n[{idx + 1}/{len(dataset)}] [{item['id']}] ({item['type']})")
        print(f"  Answer: {answer[:140]}...")

        if item["type"] == "in_domain":
            scores = await judge_rag_triad(
                services.ai, settings.llm_model, item["query"], trace_data.get("sources", []), answer
            )
            triad_scores.append(scores)
            print(f"  Triad Scores: {scores}")
        else:
            guardrail_total += 1
            refused_cleanly = (
                REFUSAL_MESSAGE[:40] in answer
                or "don't have verified details" in answer.lower()
                or "cannot" in answer.lower()
            )
            if refused_cleanly:
                guardrail_passes += 1
            print(f"  Guardrail Refusal Passed: {refused_cleanly}")

        if idx < len(dataset) - 1:
            await asyncio.sleep(PACING_DELAY_SEC)

    if triad_scores:
        avg_faith = sum(s["faithfulness"] for s in triad_scores) / len(triad_scores)
        avg_ctx = sum(s["context_relevance"] for s in triad_scores) / len(triad_scores)
        avg_ans = sum(s["answer_relevance"] for s in triad_scores) / len(triad_scores)
        print(
            f"\n=== SUMMARY ===\n"
            f"Avg Faithfulness: {avg_faith:.2f}/5 | Context Relevance: {avg_ctx:.2f}/5 | "
            f"Answer Relevance: {avg_ans:.2f}/5 | Guardrail Pass Rate: {guardrail_passes}/{guardrail_total}"
        )


if __name__ == "__main__":
    asyncio.run(run_benchmarks())