"""Retrieval service: one place that turns a query into scored, citable evidence.

Used by traditional RAG (`POST /api/chat`), job analysis, and later the LangGraph workflow as a
tool, so there is exactly one retrieval implementation (see ARCHITECTURE.md, "Request flow").
"""

import math
import threading
from collections.abc import Iterable
from typing import Literal

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from langchain_qdrant import QdrantVectorStore
from langsmith import traceable
from pydantic import BaseModel, Field
from qdrant_client import QdrantClient, models

import gradpath.tracing  # noqa: F401  (imported first so tracing starts off in every process)
from gradpath.config import Settings, get_settings

FilterKey = Literal["collection", "document_id", "topic"]


class Evidence(BaseModel):
    """One retrieved chunk with everything needed to cite it."""

    chunk_id: str
    document_id: str
    title: str
    section: str = ""
    source_url: str
    collection: str = ""
    text: str
    score: float = Field(description="Cosine similarity to the query, -1..1 (higher is closer)")


class RetrievalResult(BaseModel):
    """Evidence for one query. `insufficient` means nothing cleared the score threshold."""

    query: str
    evidence: list[Evidence]
    insufficient: bool
    best_score: float | None = None


def to_evidence(doc: Document, score: float) -> Evidence:
    """Map a LangChain `Document` from Qdrant (payload written by ingestion.index) to Evidence."""
    m = doc.metadata
    return Evidence(
        chunk_id=m["chunk_id"],
        document_id=m["document_id"],
        title=m.get("title", ""),
        section=m.get("section", "") or "",
        source_url=m.get("source_url", ""),
        collection=m.get("collection", ""),
        text=doc.page_content,
        score=score,
    )


def build_filter(filters: dict[FilterKey, str | list[str]] | None) -> models.Filter | None:
    """Translate {"collection": ["a", "b"], ...} into a Qdrant payload filter on chunk metadata."""
    if not filters:
        return None
    conditions = []
    for key, value in filters.items():
        values = [value] if isinstance(value, str) else list(value)
        conditions.append(
            models.FieldCondition(key=f"metadata.{key}", match=models.MatchAny(any=values))
        )
    return models.Filter(must=conditions)


def cap_per_document(evidence: Iterable[Evidence], k: int, cap: int | None) -> list[Evidence]:
    """Keep the best `k` items, at most `cap` from any one document (None = no cap)."""
    kept: list[Evidence] = []
    per_doc: dict[str, int] = {}
    for item in evidence:
        if cap is not None and per_doc.get(item.document_id, 0) >= cap:
            continue
        kept.append(item)
        per_doc[item.document_id] = per_doc.get(item.document_id, 0) + 1
        if len(kept) == k:
            break
    return kept


def trace_summary(out: object) -> dict:
    """Trace output for a search: chunk ids and scores, not chunk text.

    The text already appears in the model call's prompt; repeating it here would double the
    trace size. Used by `@traceable` on `search` and `search_many`.
    """
    result = out.get("output", out) if isinstance(out, dict) else out
    results = result if isinstance(result, list) else [result]
    return {
        "results": [
            {
                "insufficient": r.insufficient,
                "best_score": r.best_score,
                "chunks": [
                    {"chunk_id": e.chunk_id, "score": round(e.score, 4)} for e in r.evidence
                ],
            }
            for r in results
            if isinstance(r, RetrievalResult)
        ]
    }


class RetrievalService:
    """Semantic search over the knowledge base with a relevance threshold.

    `search` embeds the query (one Voyage request), asks Qdrant for the nearest chunks, drops
    those under `min_score`, and optionally limits chunks per document so answers can cite more
    than one source. It never invents evidence: an empty result is flagged `insufficient`, and
    callers must then say the knowledge base does not cover the question.
    """

    def __init__(
        self,
        client: QdrantClient,
        collection: str,
        embeddings: Embeddings,
        k: int = 5,
        min_score: float = 0.35,
    ):
        self.embeddings = embeddings
        # The store never embeds here: queries are embedded by `self.embeddings` and searched by
        # vector. Its collection check would embed a probe text with Voyage on every start (a
        # paid call outside the budget, and Render restarts often), so it is off (T-020 step 2).
        self.store = QdrantVectorStore(
            client=client,
            collection_name=collection,
            embedding=embeddings,
            validate_collection_config=False,
        )
        self.k = k
        self.min_score = min_score
        # Local-mode Qdrant is not documented as thread-safe; API threads share one client.
        self._search_lock = threading.Lock()

    @traceable(name="retrieve", run_type="retriever", process_outputs=trace_summary)
    def search(
        self,
        query: str,
        *,
        k: int | None = None,
        filters: dict[FilterKey, str | list[str]] | None = None,
        max_per_document: int | None = None,
    ) -> RetrievalResult:
        """Return up to `k` evidence chunks for `query` that clear `min_score`."""
        vector = self.embeddings.embed_query(query)
        return self._search_vector(query, vector, k, filters, max_per_document)

    @traceable(name="retrieve_many", run_type="retriever", process_outputs=trace_summary)
    def search_many(
        self,
        queries: list[str],
        *,
        k: int | None = None,
        filters: dict[FilterKey, str | list[str]] | None = None,
        max_per_document: int | None = None,
    ) -> list[RetrievalResult]:
        """`search` for several queries, embedding them in one batch (job analysis uses this).

        On Voyage's free tier (3 requests a minute) this turns N requests into one.
        """
        if not queries:
            return []
        return self.search_vectors(
            queries,
            self.embed_many(queries),
            k=k,
            filters=filters,
            max_per_document=max_per_document,
        )

    def embed_many(self, queries: list[str]) -> list[list[float]]:
        """Embed queries in one batch when the embeddings support it (one Voyage request)."""
        batch_fn = getattr(self.embeddings, "embed_queries", None)
        if batch_fn is None:
            return [self.embeddings.embed_query(q) for q in queries]
        return batch_fn(queries)

    def search_vectors(
        self,
        queries: list[str],
        vectors: list[list[float]],
        *,
        k: int | None = None,
        filters: dict[FilterKey, str | list[str]] | None = None,
        max_per_document: int | None = None,
    ) -> list[RetrievalResult]:
        """Search with already-embedded queries (search_many, and the eval runner to time
        embedding and vector search separately)."""
        return [
            self._search_vector(q, v, k, filters, max_per_document)
            for q, v in zip(queries, vectors, strict=True)
        ]

    def dense_scores(self, vector: list[float], chunk_ids: list[str]) -> dict[str, float]:
        """Cosine similarity of `vector` to stored chunks, by chunk id (unknown ids are left out).

        Hybrid search (T-010) returns chunks that only keyword search found; the relevance
        threshold is cosine, so those chunks need a cosine score too. Reads the stored vectors.
        """
        if not chunk_ids:
            return {}
        from gradpath.ingestion.index import point_id

        with self._search_lock:
            points = self.store.client.retrieve(
                self.store.collection_name,
                ids=[point_id(c) for c in chunk_ids],
                with_vectors=True,
                with_payload=True,
            )
        q_norm = math.sqrt(sum(x * x for x in vector))
        scores = {}
        for p in points:
            v = p.vector
            if isinstance(
                v, dict
            ):  # a named-vector collection: the dense vector is the unnamed one
                v = v.get("", next(iter(v.values()), None))
            if not v or not q_norm:
                continue
            norm = math.sqrt(sum(x * x for x in v))
            dot = sum(a * b for a, b in zip(vector, v, strict=True))
            scores[p.payload["metadata"]["chunk_id"]] = dot / (q_norm * norm) if norm else 0.0
        return scores

    def _search_vector(
        self,
        query: str,
        vector: list[float],
        k: int | None,
        filters: dict[FilterKey, str | list[str]] | None,
        max_per_document: int | None,
    ) -> RetrievalResult:
        """Nearest chunks to `vector`, thresholded and optionally capped per document."""
        k = k or self.k
        # Over-fetch when capping per document, so the cap doesn't leave the result short.
        fetch_k = k * 3 if max_per_document else k
        with self._search_lock:
            hits = self.store.similarity_search_with_score_by_vector(
                vector, k=fetch_k, filter=build_filter(filters)
            )
        ranked = [to_evidence(doc, score) for doc, score in hits]
        best = ranked[0].score if ranked else None
        relevant = [e for e in ranked if e.score >= self.min_score]
        evidence = cap_per_document(relevant, k, max_per_document)
        return RetrievalResult(
            query=query, evidence=evidence, insufficient=not evidence, best_score=best
        )


def get_retrieval_service(settings: Settings | None = None) -> RetrievalService:
    """Build the service from settings: Qdrant client + Voyage query embeddings (rate-limited)."""
    from gradpath.ingestion.embed import build_query_embeddings
    from gradpath.ingestion.index import get_qdrant_client

    s = settings or get_settings()
    if s.app_mode != "local" and not s.qdrant_url:
        # The budget and cache write to Qdrant from several threads; the local folder client is
        # not thread-safe, and the counters would land beside the index. Live mode never gets here
        # without QDRANT_URL (`api/main.open_retrieval` keeps the knowledge base closed instead).
        raise RuntimeError("live mode needs QDRANT_URL (a Qdrant server)")
    client = get_qdrant_client(s)
    embeddings = build_query_embeddings(s)  # no document cache: queries only
    if s.app_mode != "local":
        # Deployed: every paid query embedding goes through the persistent cache and budget.
        from gradpath.retrieval.budget import EmbedBudget
        from gradpath.retrieval.guarded import GuardedEmbeddings
        from gradpath.retrieval.query_cache import QueryCache

        embeddings = GuardedEmbeddings(
            embeddings,
            QueryCache(client, s.query_cache_collection, s.embed_model, s.query_cache_max),
            EmbedBudget(client, s.usage_collection, s.embed_budget_daily, s.embed_budget_total),
        )
    return RetrievalService(
        client,
        s.qdrant_collection,
        embeddings,
        k=s.retrieval_k,
        min_score=s.retrieval_min_score,
    )
