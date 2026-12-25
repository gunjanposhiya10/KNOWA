
import chromadb
from pathlib import Path


# ==========================================
# CHROMADB CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

CHROMA_DB_DIR = BASE_DIR / "chroma_db"

client = chromadb.PersistentClient(
    path=str(CHROMA_DB_DIR)
)


# ==========================================
# COLLECTION CONFIGURATION
# ==========================================

# Old BGE-M3 collection is preserved.
OLD_COLLECTION_NAME = "knowa_documents"

# New multilingual-e5-small collection.
NEW_COLLECTION_NAME = "knowa_documents_e5"

BATCH_SIZE = 500


# ==========================================
# GET OLD COLLECTION
# ==========================================

old_collection = client.get_or_create_collection(
    name=OLD_COLLECTION_NAME,
    metadata={"hnsw:space": "cosine"}
)


# ==========================================
# GET NEW E5 COLLECTION
# ==========================================

collection = client.get_or_create_collection(
    name=NEW_COLLECTION_NAME,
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

    # ======================================
    # PREPARE CHUNKS AND METADATA
    # ======================================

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

        chunk_id = (
            f"doc_{document_id}_chunk_{chunk_index}"
        )

        ids.append(chunk_id)

        documents.append(chunk_text)

        metadata = {
            "document_id": int(document_id),
            "user_id": int(user_id),
            "chunk_index": int(chunk_index),
            "detected_language": str(detected_language),
            "source_type": str(source_type)
        }

        if source_number is not None:
            metadata["source_number"] = int(source_number)

        metadatas.append(metadata)

    # ======================================
    # PREPARE EMBEDDINGS
    # ======================================

    embeddings = [
        [float(value) for value in embedding]
        for embedding in embeddings
    ]

    # Validate E5 embedding dimensions.
    for embedding in embeddings:
        if len(embedding) != 384:
            raise ValueError(
                f"Expected 384-dimensional E5 embedding, "
                f"received {len(embedding)} dimensions."
            )

    # ======================================
    # INSERT IN BATCHES
    # ======================================

    total_chunks = len(ids)

    for start in range(0, total_chunks, BATCH_SIZE):

        end = start + BATCH_SIZE

        collection.upsert(
            ids=ids[start:end],
            embeddings=embeddings[start:end],
            documents=documents[start:end],
            metadatas=metadatas[start:end]
        )

        print(
            f"Stored {min(end, total_chunks)} "
            f"of {total_chunks} chunks in E5 ChromaDB."
        )

    # ======================================
    # REMOVE OUTDATED CHUNKS
    # ======================================

    existing = collection.get(
        where={
            "document_id": int(document_id)
        }
    )

    current_ids = set(ids)

    outdated_ids = [
        existing_id
        for existing_id in existing["ids"]
        if existing_id not in current_ids
    ]

    if outdated_ids:
        collection.delete(ids=outdated_ids)

    print(
        f"Successfully stored {total_chunks} "
        f"E5 embeddings for document {document_id}."
    )

    return total_chunks


# ==========================================
# DELETE DOCUMENT EMBEDDINGS
# ==========================================

def delete_document_embeddings(document_id: int):

    collection.delete(
        where={
            "document_id": int(document_id)
        }
    )

    print(
        f"Deleted E5 vectors for document ID: {document_id}"
    )
