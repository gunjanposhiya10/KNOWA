
import chromadb
from pathlib import Path


# ==========================================
# CHROMADB CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent
CHROMA_DB_DIR = BASE_DIR / "chroma_db"

client = chromadb.PersistentClient(path=str(CHROMA_DB_DIR))

collection = client.get_or_create_collection(
    name="knowa_documents",
    metadata={"hnsw:space": "cosine"}
)


# ==========================================
# GET COLLECTION
# ==========================================

def get_collection():
    return collection


# ==========================================
# STORE DOCUMENT EMBEDDINGS
# ==========================================

def store_document_embeddings(
    document_id: int,
    user_id: int,
    chunks: list,
    embeddings: list
):
    if document_id <= 0:
        raise ValueError("Invalid document ID.")

    if user_id <= 0:
        raise ValueError("Invalid user ID.")

    if len(chunks) != len(embeddings):
        raise ValueError(
            "Number of chunks and embeddings must be equal."
        )

    if not chunks:
        return 0

    ids = []
    documents = []
    metadatas = []

    for chunk in chunks:

        chunk_index = chunk["chunk_index"]
        chunk_text = chunk["chunk_text"]

        detected_language = chunk.get(
            "detected_language", "unknown"
        )

        source_type = chunk.get(
            "source_type", "document"
        )

        source_number = chunk.get("source_number")

        chunk_id = f"doc_{document_id}_chunk_{chunk_index}"

        ids.append(chunk_id)
        documents.append(chunk_text)

        metadata = {
            "document_id": int(document_id),
            "user_id": int(user_id),
            "chunk_index": int(chunk_index),
            "detected_language": str(detected_language),
            "source_type": str(source_type)
        }

        # ChromaDB metadata cannot contain None values.
        if source_number is not None:
            metadata["source_number"] = int(source_number)

        metadatas.append(metadata)

    embeddings = [
        [float(value) for value in embedding]
        for embedding in embeddings
    ]

    collection.upsert(
        ids=ids,
        embeddings=embeddings,
        documents=documents,
        metadatas=metadatas
    )

    # Remove outdated chunks if a document was reprocessed.
    existing = collection.get(
        where={"document_id": int(document_id)}
    )

    current_ids = set(ids)

    outdated_ids = [
        existing_id
        for existing_id in existing["ids"]
        if existing_id not in current_ids
    ]

    if outdated_ids:
        collection.delete(ids=outdated_ids)

    return len(ids)


# ==========================================
# DELETE DOCUMENT EMBEDDINGS
# ==========================================

def delete_document_embeddings(document_id: int):

    collection.delete(
        where={"document_id": int(document_id)}
    )

    print(f"Deleted vectors for document ID: {document_id}")
