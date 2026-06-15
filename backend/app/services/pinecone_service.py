"""
Pinecone RAG service.

Responsibilities:
- Embed text chunks using Gemini text-embedding-004 (free tier, same key as generation).
- Upsert debate context chunks into a Pinecone index keyed by content hash.
- Query the index semantically for a given topic and return matching chunks.

Gracefully no-ops (returns empty / skips upsert) when:
- PINECONE_API_KEY is not set, OR
- PINECONE_INDEX_NAME is not set, OR
- Any embedding / Pinecone API call fails.
"""

from __future__ import annotations

import hashlib
import logging
import time
from typing import Any

import requests

from app.config import settings

logger = logging.getLogger(__name__)

# Gemini embedding dimensions for gemini-embedding-001
_EMBEDDING_DIM = 3072
# Minimum cosine similarity score to treat a Pinecone result as relevant
_SCORE_THRESHOLD = 0.70
# How many neighbours to retrieve
_TOP_K = 8


# ---------------------------------------------------------------------------
# Lazy singleton – only initialise the Pinecone client when first needed.
# ---------------------------------------------------------------------------

_index: Any = None  # pinecone.Index | None


def _get_index() -> Any | None:
    """Return a connected Pinecone Index, creating it if necessary."""
    global _index
    if _index is not None:
        return _index

    if not settings.pinecone_api_key or not settings.pinecone_index_name:
        logger.debug("Pinecone not configured – skipping vector store.")
        return None

    try:
        from pinecone import Pinecone, ServerlessSpec  # type: ignore

        pc = Pinecone(api_key=settings.pinecone_api_key)
        index_name = settings.pinecone_index_name

        existing = [idx.name for idx in pc.list_indexes()]
        if index_name not in existing:
            logger.info("Creating Pinecone index '%s' (dim=%d)...", index_name, _EMBEDDING_DIM)
            pc.create_index(
                name=index_name,
                dimension=_EMBEDDING_DIM,
                metric="cosine",
                spec=ServerlessSpec(cloud="aws", region="us-east-1"),
            )
            # Wait until the index is ready
            for _ in range(20):
                desc = pc.describe_index(index_name)
                if desc.status.get("ready", False):
                    break
                time.sleep(2)

        _index = pc.Index(index_name)
        logger.info("Connected to Pinecone index '%s'.", index_name)
        return _index

    except Exception as exc:
        logger.error("Failed to initialise Pinecone: %s", exc)
        return None


# ---------------------------------------------------------------------------
# Embedding via Gemini text-embedding-004 REST API
# ---------------------------------------------------------------------------

def _embed(text: str) -> list[float] | None:
    """Return a 768-dim embedding vector for *text*, or None on failure."""
    if not settings.gemini_api_key:
        logger.warning("No GEMINI_API_KEY – cannot embed text.")
        return None

    url = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.gemini_embedding_model}:embedContent"
    )
    payload = {
        "model": f"models/{settings.gemini_embedding_model}",
        "content": {"parts": [{"text": text[:8000]}]},  # token-safe truncation
    }
    try:
        resp = requests.post(
            url,
            params={"key": settings.gemini_api_key},
            json=payload,
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json()["embedding"]["values"]
    except Exception as exc:
        logger.warning("Gemini embedding failed: %s", exc)
        return None


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def upsert_chunks(chunks: list[dict[str, str]], topic: str) -> None:
    """
    Embed each chunk and upsert into Pinecone.

    Each vector is stored with metadata: {topic, title, source, text_snippet}.
    Duplicate chunks (same URL / content) are silently overwritten because we
    use a stable content-hash as the vector ID.
    """
    index = _get_index()
    if index is None:
        return

    vectors: list[dict] = []
    for chunk in chunks:
        text = chunk.get("text", "")
        if not text:
            continue

        vec_id = chunk.get("id") or hashlib.sha256(text.encode()).hexdigest()[:16]
        embedding = _embed(text)
        if embedding is None:
            continue

        vectors.append({
            "id": vec_id,
            "values": embedding,
            "metadata": {
                "topic": topic,
                "title": chunk.get("title", ""),
                "source": chunk.get("source", ""),
                "text": text[:1000],  # Pinecone metadata value limit is ~40KB total
            },
        })

    if not vectors:
        return

    max_retries = 3
    delay = 1.0
    for attempt in range(max_retries):
        try:
            # Pinecone upsert accepts up to 100 vectors per call
            for i in range(0, len(vectors), 100):
                index.upsert(vectors=vectors[i : i + 100])
            logger.info("Upserted %d vectors for topic '%s'.", len(vectors), topic)
            return
        except Exception as exc:
            logger.warning(
                "Pinecone upsert failed (attempt %d/%d): %s. Retrying in %.1fs...",
                attempt + 1, max_retries, exc, delay,
            )
            if attempt < max_retries - 1:
                time.sleep(delay)
                delay *= 2
            else:
                logger.error("Pinecone upsert failed after %d attempts: %s", max_retries, exc)


def query_chunks(topic: str) -> list[dict[str, str]]:
    """
    Semantically query Pinecone for chunks relevant to *topic*.

    Returns a list of context dicts (same shape as Tavily results) whose
    cosine similarity score exceeds _SCORE_THRESHOLD.
    Returns an empty list if Pinecone is unconfigured or the query fails.
    """
    index = _get_index()
    if index is None:
        return []

    embedding = _embed(topic)
    if embedding is None:
        return []

    max_retries = 3
    delay = 1.0
    result = None
    for attempt in range(max_retries):
        try:
            result = index.query(
                vector=embedding,
                top_k=_TOP_K,
                include_metadata=True,
            )
            break
        except Exception as exc:
            logger.warning(
                "Pinecone query failed (attempt %d/%d): %s. Retrying in %.1fs...",
                attempt + 1, max_retries, exc, delay,
            )
            if attempt < max_retries - 1:
                time.sleep(delay)
                delay *= 2
            else:
                logger.error("Pinecone query failed after %d attempts: %s", max_retries, exc)
                return []

    if result is None:
        return []

    chunks: list[dict[str, str]] = []
    for match in result.get("matches", []):
        score: float = match.get("score", 0.0)
        if score < _SCORE_THRESHOLD:
            continue
        meta = match.get("metadata", {})
        chunks.append({
            "id": match["id"],
            "title": meta.get("title", "Pinecone result"),
            "text": meta.get("text", ""),
            "source": meta.get("source", "pinecone"),
        })

    logger.info(
        "Pinecone query for '%s' returned %d relevant chunks (threshold=%.2f).",
        topic, len(chunks), _SCORE_THRESHOLD,
    )
    return chunks
