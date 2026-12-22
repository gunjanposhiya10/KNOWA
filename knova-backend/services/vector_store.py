
import chromadb
from pathlib import Path


# ==========================================
# CHROMADB CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

CHROMA_DB_DIR = BASE_DIR / "chroma_db"


# Initialize persistent ChromaDB client
client = chromadb.PersistentClient(
    path=str(CHROMA_DB_DIR)
)


# Create or access KNOWA collection
collection = client.get_or_create_collection(
    name="knowa_documents",
    metadata={"hnsw:space": "cosine"}
)


# ==========================================
# GET COLLECTION
# ==========================================

def get_collection():
    """
    Return the KNOWA ChromaDB collection.
    """
    return collection


# ==========================================
# STORE DOCUMENT EMBEDDINGS
# ==========================================

def store_document_embeddings(
    document_id: int,
    chunks: list,
    embeddings: list
):
    """
    Store document chunks and their embeddings in ChromaDB.

    Each chunk contains:
        chunk_index
        chunk_text
        detected_language
    """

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

        # Unique ID for each document chunk
        chunk_id = (
            f"doc_{document_id}_chunk_{chunk_index}"
        )

        ids.append(chunk_id)
        documents.append(chunk_text)

        metadatas.append({
            "document_id": int(document_id),
            "chunk_index": int(chunk_index),
            "detected_language": str(detected_language)
        })

    # Convert embedding values into Python floats
    embeddings = [
        [float(value) for value in embedding]
        for embedding in embeddings
    ]

    # Insert or update vectors
    collection.upsert(
        ids=ids,
        embeddings=embeddings,
        documents=documents,
        metadatas=metadatas
    )

    # Remove outdated chunks if the document was re-chunked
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
    """
    Delete all vectors belonging to a document
    from ChromaDB.
    """

    collection.delete(
        where={"document_id": int(document_id)}
    )

    print(
        f"Deleted vectors for document ID: {document_id}"
    )
