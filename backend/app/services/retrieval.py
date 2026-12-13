import logging
from pathlib import Path
import chromadb
from chromadb.config import Settings as ChromaSettings
from ..config import settings

logger = logging.getLogger(__name__)

_chroma_client = None


def get_chroma_client():
    global _chroma_client
    if _chroma_client is not None:
        return _chroma_client

    if settings.chroma_mode == "http":
        try:
            client = chromadb.HttpClient(
                host=settings.chroma_host,
                port=settings.chroma_port,
                settings=ChromaSettings(anonymized_telemetry=False),
            )
            client.heartbeat()
            _chroma_client = client
            return _chroma_client
        except Exception as e:
            logger.warning(f"Chroma HTTP connection failed ({e}), falling back to PersistentClient")

    # PersistentClient for local self-contained operation
    persist_path = Path(settings.chroma_persist_directory)
    persist_path.mkdir(parents=True, exist_ok=True)
    _chroma_client = chromadb.PersistentClient(
        path=str(persist_path),
        settings=ChromaSettings(anonymized_telemetry=False),
    )
    return _chroma_client


def get_collection():
    client = get_chroma_client()
    return client.get_or_create_collection(
        name="legallens_documents",
        metadata={"hnsw:space": "cosine"},
    )


def index_document(document_id: str, text: str) -> int:
    """Splits document text into semantic chunks and indexes them into ChromaDB."""
    chunk_size = 800
    stride = 600  # 200 char overlap
    
    chunks: list[str] = []
    start = 0
    while start < len(text):
        chunk = text[start:start + chunk_size].strip()
        if len(chunk) > 40:
            chunks.append(chunk)
        start += stride

    if not chunks:
        if text.strip():
            chunks = [text.strip()[:1000]]
        else:
            return 0

    col = get_collection()
    
    # Remove any existing chunks for this document
    try:
        col.delete(where={"document_id": document_id})
    except Exception:
        pass

    ids = [f"{document_id}-{i}" for i in range(len(chunks))]
    metadatas = [
        {
            "document_id": document_id,
            "chunk_index": i,
            "total_chunks": len(chunks),
        }
        for i in range(len(chunks))
    ]
    
    col.upsert(ids=ids, documents=chunks, metadatas=metadatas)
    return len(chunks)


def retrieve(document_id: str, question: str, n_results: int = 4) -> list[dict]:
    """Retrieves the most semantically relevant chunks for a question."""
    try:
        col = get_collection()
        results = col.query(
            query_texts=[question],
            n_results=n_results,
            where={"document_id": document_id},
        )
        
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0] if "distances" in results else []
        
        formatted = []
        for idx, doc in enumerate(docs):
            meta = metas[idx] if idx < len(metas) else {}
            dist = distances[idx] if idx < len(distances) else None
            formatted.append({
                "text": doc,
                "chunk_index": meta.get("chunk_index", idx),
                "relevance_score": round(1 - dist, 3) if dist is not None else 0.85,
            })
        return formatted
    except Exception as e:
        logger.error(f"Error querying ChromaDB: {e}")
        return []


def delete_document_embeddings(document_id: str) -> None:
    """Deletes all vector embeddings associated with a document."""
    try:
        col = get_collection()
        col.delete(where={"document_id": document_id})
    except Exception as e:
        logger.warning(f"Could not delete vectors for document {document_id}: {e}")
