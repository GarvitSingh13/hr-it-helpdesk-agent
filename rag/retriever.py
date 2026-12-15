"""Policy retriever with similarity thresholding and metadata-grounded citations."""

from __future__ import annotations

from dataclasses import dataclass

from app.config import get_settings
from rag.ingest import get_policy_collection


@dataclass(frozen=True)
class RetrievedChunk:
    """A retrieved policy chunk with verified metadata and cosine similarity score."""

    content: str
    document: str
    section: str
    source_file: str
    score: float


@dataclass(frozen=True)
class RetrievalResult:
    """Result of querying the policy vector store."""

    query: str
    threshold: float
    relevant_chunks: list[RetrievedChunk]
    all_chunks: list[RetrievedChunk]

    @property
    def found_relevant(self) -> bool:
        return len(self.relevant_chunks) > 0

    @property
    def best_score(self) -> float:
        return self.all_chunks[0].score if self.all_chunks else 0.0

    def citations(self) -> list[dict[str, str | float]]:
        """Return unique document+section citations strictly from retrieval metadata."""
        seen: set[tuple[str, str]] = set()
        items: list[dict[str, str | float]] = []
        for chunk in self.relevant_chunks:
            key = (chunk.document, chunk.section)
            if key not in seen:
                seen.add(key)
                items.append(
                    {
                        "document": chunk.document,
                        "section": chunk.section,
                        "source_file": chunk.source_file,
                        "score": chunk.score,
                    }
                )
        return items


BGE_QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


def _format_embedding_query(query: str, model_name: str) -> str:
    """Apply BGE's recommended instruction prefix when using a BGE embedding model."""
    if "bge" in model_name.lower() and not query.startswith(BGE_QUERY_PREFIX):
        return BGE_QUERY_PREFIX + query
    return query


def retrieve_policies(
    query: str,
    top_k: int | None = None,
    threshold: float | None = None,
) -> RetrievalResult:
    """Query ChromaDB for policy chunks and filter by cosine similarity threshold."""
    settings = get_settings()
    k = top_k if top_k is not None else settings.rag_top_k
    cutoff = threshold if threshold is not None else settings.rag_similarity_threshold

    collection = get_policy_collection(create=False)
    total = collection.count()
    if total == 0:
        return RetrievalResult(
            query=query,
            threshold=cutoff,
            relevant_chunks=[],
            all_chunks=[],
        )

    search_text = _format_embedding_query(query, settings.embedding_model)
    raw = collection.query(
        query_texts=[search_text],
        n_results=min(k, total),
        include=["documents", "metadatas", "distances"],
    )

    docs = raw.get("documents", [[]])[0]
    metas = raw.get("metadatas", [[]])[0]
    distances = raw.get("distances", [[]])[0]

    all_hits: list[RetrievedChunk] = []
    for doc, meta, dist in zip(docs, metas, distances):
        # Chroma cosine distance = 1 - cosine_similarity
        score = round(1.0 - float(dist), 4)
        all_hits.append(
            RetrievedChunk(
                content=doc,
                document=str(meta["document"]),
                section=str(meta["section"]),
                source_file=str(meta["source_file"]),
                score=score,
            )
        )

    all_hits.sort(key=lambda c: c.score, reverse=True)
    relevant_hits = [c for c in all_hits if c.score >= cutoff]

    return RetrievalResult(
        query=query,
        threshold=cutoff,
        relevant_chunks=relevant_hits,
        all_chunks=all_hits,
    )
