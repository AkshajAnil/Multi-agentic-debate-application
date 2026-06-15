"""
LlamaIndex-backed RAG service.

Chunking, node creation, embedding, and vector indexing are handled by
LlamaIndex. Tavily provides raw web content, LlamaIndex turns it into nodes,
and Pinecone stores/querys the resulting vectors.
"""

from __future__ import annotations

import hashlib
import logging
import time
from typing import List

import requests
from pydantic import Field, PrivateAttr
from llama_index.core import Document, StorageContext, VectorStoreIndex
from llama_index.core.embeddings import BaseEmbedding
from llama_index.core.node_parser import SentenceSplitter
from llama_index.vector_stores.pinecone import PineconeVectorStore

from app.config import settings

logger = logging.getLogger(__name__)

_TOP_K = 8
_SCORE_THRESHOLD = 0.70


class GeminiRestEmbedding(BaseEmbedding):
    model_name: str = Field(default="gemini-embedding-001")
    api_key: str = Field(default="")
    output_dimensionality: int = Field(default=768)
    _session: requests.Session = PrivateAttr(default_factory=requests.Session)

    def _embed(self, text: str, task_type: str) -> list[float]:
        response = self._session.post(
            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:embedContent",
            params={"key": self.api_key},
            json={
                "content": {"parts": [{"text": text[:8000]}]},
                "taskType": task_type,
                "outputDimensionality": self.output_dimensionality,
            },
            timeout=30,
        )
        response.raise_for_status()
        payload = response.json()
        return payload["embedding"]["values"]

    def _get_query_embedding(self, query: str) -> list[float]:
        return self._embed(query, "RETRIEVAL_QUERY")

    def _get_text_embedding(self, text: str) -> list[float]:
        return self._embed(text, "RETRIEVAL_DOCUMENT")

    def _get_text_embeddings(self, texts: List[str]) -> List[List[float]]:
        return [self._get_text_embedding(text) for text in texts]

    async def _aget_query_embedding(self, query: str) -> list[float]:
        return self._get_query_embedding(query)

    async def _aget_text_embedding(self, text: str) -> list[float]:
        return self._get_text_embedding(text)

    async def _aget_text_embeddings(self, texts: List[str]) -> List[List[float]]:
        return self._get_text_embeddings(texts)


_embed_model: GeminiRestEmbedding | None = None


def _get_embed_model() -> GeminiRestEmbedding | None:
    global _embed_model
    if _embed_model is not None:
        return _embed_model

    if not settings.gemini_api_key:
        logger.debug("Gemini API key not configured; LlamaIndex embedding unavailable.")
        return None

    _embed_model = GeminiRestEmbedding(
        model_name=settings.gemini_embedding_model,
        api_key=settings.gemini_api_key,
        output_dimensionality=settings.gemini_embedding_dimensionality,
    )
    return _embed_model


def _get_vector_store() -> PineconeVectorStore | None:
    if not settings.pinecone_api_key or not settings.pinecone_index_name:
        logger.debug("Pinecone not configured, skipping vector store.")
        return None

    try:
        from pinecone import Pinecone, ServerlessSpec

        pc = Pinecone(api_key=settings.pinecone_api_key)
        index_name = settings.pinecone_index_name

        existing = [idx.name for idx in pc.list_indexes()]
        if index_name not in existing:
            logger.info("Creating Pinecone index '%s' (dim=%d)...", index_name, settings.gemini_embedding_dimensionality)
            pc.create_index(
                name=index_name,
                dimension=settings.gemini_embedding_dimensionality,
                metric="cosine",
                spec=ServerlessSpec(cloud="aws", region="us-east-1"),
            )
            for _ in range(20):
                desc = pc.describe_index(index_name)
                if desc.status.get("ready", False):
                    break
                time.sleep(2)
        pinecone_index = pc.Index(index_name)
        vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
        logger.info("Connected to Pinecone index '%s'.", index_name)
        return vector_store
    except Exception as exc:
        logger.error("Failed to initialise Pinecone/LlamaIndex: %s", exc)
        return None


def _chunk_to_document(chunk: dict[str, str]) -> Document:
    return Document(
        text=chunk.get("text", ""),
        metadata={
            "title": chunk.get("title", ""),
            "source": chunk.get("source", ""),
        },
        id_=chunk.get("id") or hashlib.sha256(chunk.get("text", "").encode()).hexdigest()[:16],
    )


def upsert_chunks(chunks: list[dict[str, str]], topic: str) -> None:
    vector_store = _get_vector_store()
    embed_model = _get_embed_model()
    if vector_store is None or embed_model is None:
        return

    documents = [_chunk_to_document(chunk) for chunk in chunks if chunk.get("text")]
    if not documents:
        return

    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    max_retries = 3
    delay = 1.0
    for attempt in range(max_retries):
        try:
            VectorStoreIndex.from_documents(
                documents,
                storage_context=storage_context,
                embed_model=embed_model,
                transformations=[
                    SentenceSplitter(
                        chunk_size=settings.rag_chunk_size,
                        chunk_overlap=settings.rag_chunk_overlap,
                    )
                ],
            )
            logger.info("Upserted %d source chunks for topic '%s'.", len(documents), topic)
            return
        except Exception as exc:
            logger.warning(
                "LlamaIndex/Pinecone upsert failed (attempt %d/%d): %s. Retrying in %.1fs...",
                attempt + 1,
                max_retries,
                exc,
                delay,
            )
            if attempt < max_retries - 1:
                time.sleep(delay)
                delay *= 2
            else:
                logger.error("LlamaIndex/Pinecone upsert failed after %d attempts: %s", max_retries, exc)


def query_chunks(topic: str) -> list[dict[str, str]]:
    vector_store = _get_vector_store()
    embed_model = _get_embed_model()
    if vector_store is None or embed_model is None:
        return []

    try:
        query_index = VectorStoreIndex.from_vector_store(vector_store, embed_model=embed_model)
        retriever = query_index.as_retriever(similarity_top_k=_TOP_K)
        matches = retriever.retrieve(topic)
    except Exception as exc:
        logger.error("LlamaIndex/Pinecone query failed: %s", exc)
        return []

    chunks: list[dict[str, str]] = []
    for match in matches:
        score = getattr(match, "score", 0.0) or 0.0
        if score < _SCORE_THRESHOLD:
            continue
        node = match.node
        metadata = getattr(node, "metadata", {}) or {}
        chunks.append(
            {
                "id": getattr(node, "node_id", None) or hashlib.sha256(node.get_content().encode()).hexdigest()[:16],
                "title": metadata.get("title", "Pinecone result"),
                "text": node.get_content(),
                "source": metadata.get("source", "pinecone"),
            }
        )

    logger.info(
        "LlamaIndex/Pinecone query for '%s' returned %d relevant chunks (threshold=%.2f).",
        topic,
        len(chunks),
        _SCORE_THRESHOLD,
    )
    return chunks
