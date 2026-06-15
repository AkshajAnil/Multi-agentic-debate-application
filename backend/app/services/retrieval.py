"""
Retrieval pipeline:

1. Query Pinecone first for relevant chunks.
2. If Pinecone misses, optionally reuse cached session context.
3. Only then call Tavily for fresh web search.
4. Tavily results are returned immediately and upserted into Pinecone in a background thread.

This keeps Pinecone as the primary semantic retrieval layer while avoiding the
old synchronous upsert-then-query pattern in the same request.
"""

from __future__ import annotations

import logging
import threading
import time
from hashlib import sha256

from tavily import TavilyClient

from app.config import settings
from app.services.cache import cache
from app.services.llamaindex_pinecone_service import query_chunks, upsert_chunks

logger = logging.getLogger(__name__)


def _tavily_context(topic: str) -> list[dict[str, str]]:
    client = TavilyClient(api_key=settings.tavily_api_key)
    enhanced_query = f"{topic} (academic research OR empirical evidence OR expert analysis OR scholarly consensus)"
    response = client.search(
        query=enhanced_query,
        search_depth="advanced",
        max_results=10,
        include_answer=True,
    )
    results = response.get("results", [])
    context: list[dict[str, str]] = []

    if response.get("answer"):
        context.append(
            {
                "id": f"tavily-answer-{sha256(topic.encode()).hexdigest()[:8]}",
                "title": "Tavily answer summary",
                "text": response["answer"],
                "source": "tavily",
            }
        )

    for index, item in enumerate(results, start=1):
        url = item.get("url", "")
        content = item.get("content") or item.get("raw_content") or ""
        context.append(
            {
                "id": f"tavily-{sha256((url or topic + str(index)).encode()).hexdigest()[:8]}",
                "title": item.get("title") or f"Search result {index}",
                "text": content[:2500],
                "source": url or "tavily",
            }
        )

    return context


def _tavily_with_retry(topic: str) -> list[dict[str, str]] | None:
    """Run Tavily search with up to 3 attempts and exponential backoff."""
    if not settings.tavily_api_key:
        return None

    max_retries = 3
    delay = 1.0
    for attempt in range(max_retries):
        try:
            context = _tavily_context(topic)
            if context:
                return context
        except Exception as exc:
            logger.warning(
                "Tavily search failed (attempt %d/%d): %s. Retrying in %.1fs...",
                attempt + 1,
                max_retries,
                exc,
                delay,
            )
            if attempt < max_retries - 1:
                time.sleep(delay)
                delay *= 2
            else:
                logger.error("Tavily search failed after %d attempts: %s", max_retries, exc)
    return None


def _upsert_in_background(chunks: list[dict[str, str]], topic: str) -> None:
    def worker() -> None:
        try:
            upsert_chunks(chunks, topic)
        except Exception as exc:
            logger.warning("Background Pinecone upsert failed: %s", exc)

    threading.Thread(target=worker, daemon=True).start()


def get_context(
    topic: str,
    session_id: str | None,
    force_refresh: bool,
) -> tuple[str, list[dict[str, str]]]:
    """
    Return (source_label, context_chunks) for a debate topic.
    """

    cached_context: list[dict[str, str]] | None = None
    if session_id and not force_refresh:
        cached = cache.get_json(f"chat:context:{session_id}")
        if cached:
            cached_context = cached.get("context", [])

    pinecone_chunks = query_chunks(topic)
    if pinecone_chunks and not force_refresh:
        logger.info("Agents will read %d chunks from Pinecone for '%s'.", len(pinecone_chunks), topic)
        return "pinecone_rag", pinecone_chunks

    if cached_context and not force_refresh:
        is_mock = any(item.get("source") == "mock" for item in cached_context)
        if not is_mock:
            return "redis_context", cached_context

    tavily_chunks = _tavily_with_retry(topic)
    if tavily_chunks:
        logger.info(
            "Tavily returned %d chunks for '%s'. Returning them directly and refreshing Pinecone in the background...",
            len(tavily_chunks),
            topic,
        )
        _upsert_in_background(tavily_chunks, topic)
        return "tavily_direct", tavily_chunks

    logger.warning("Using mock local fallback context for debate topic: '%s'", topic)
    return "mock_local", [
        {
            "id": f"mock-{sha256(topic.encode()).hexdigest()[:8]}",
            "title": "Mock retrieval context",
            "text": f"Local placeholder retrieval context for debating: {topic}",
            "source": "mock",
        }
    ]
