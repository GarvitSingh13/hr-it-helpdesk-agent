"""Idempotent ingestion of HR/IT Markdown policies into persisted ChromaDB."""

from __future__ import annotations

from pathlib import Path
import chromadb
from chromadb.utils import embedding_functions

from app.config import PROJECT_ROOT, get_settings
from rag.chunker import load_all_policy_chunks


DEFAULT_POLICIES_DIR = PROJECT_ROOT / "data" / "policies"


def get_policy_collection(create: bool = True, reset_on_model_change: bool = False):
    """Open the persisted ChromaDB collection configured with cosine distance."""
    settings = get_settings()
    persist_path = Path(settings.chroma_persist_dir)
    persist_path.mkdir(parents=True, exist_ok=True)

    client = chromadb.PersistentClient(path=str(persist_path))
    embedding_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
        model_name=settings.embedding_model
    )
    if create:
        if reset_on_model_change:
            try:
                existing_col = client.get_collection(name=settings.chroma_collection_name)
                existing_model = (existing_col.metadata or {}).get("embedding_model")
                if existing_model != settings.embedding_model:
                    client.delete_collection(name=settings.chroma_collection_name)
            except Exception:
                pass
        return client.get_or_create_collection(
            name=settings.chroma_collection_name,
            embedding_function=embedding_fn,
            metadata={"hnsw:space": "cosine", "embedding_model": settings.embedding_model},
        )
    return client.get_collection(
        name=settings.chroma_collection_name,
        embedding_function=embedding_fn,
    )


def ingest_policies(policies_dir: Path = DEFAULT_POLICIES_DIR) -> dict[str, int]:
    """Ingest all Markdown policies into ChromaDB without creating duplicates."""
    chunks = load_all_policy_chunks(policies_dir)
    if not chunks:
        raise RuntimeError(f"No policy chunks found in {policies_dir}")

    collection = get_policy_collection(create=True, reset_on_model_change=True)

    desired_ids = [c.chunk_id for c in chunks]
    existing = collection.get(include=[])
    existing_ids = set(existing.get("ids", []))
    stale_ids = sorted(existing_ids - set(desired_ids))
    if stale_ids:
        collection.delete(ids=stale_ids)

    collection.upsert(
        ids=desired_ids,
        documents=[c.text for c in chunks],
        metadatas=[
            {
                "document": c.document,
                "section": c.section,
                "source_file": c.source_file,
                "chunk_index": c.chunk_index,
            }
            for c in chunks
        ],
    )

    return {
        "files": len(list(policies_dir.glob("*.md"))),
        "chunks_upserted": len(chunks),
        "stale_deleted": len(stale_ids),
        "total_in_collection": collection.count(),
    }


if __name__ == "__main__":
    stats = ingest_policies()
    print("RAG ingestion complete:", stats)
