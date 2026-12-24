
from services.embedding_service import generate_embeddings
from services.vector_store import get_collection


# Minimum similarity for keeping a retrieved chunk.
# This is an initial threshold and can be adjusted after testing.
MIN_SIMILARITY = 0.30


def retrieve_relevant_chunks(
    question: str,
    user_id: int,
    top_k: int = 5,
    min_similarity: float = MIN_SIMILARITY
):
    """
    Retrieve relevant document chunks belonging to a specific user.

    Only chunks meeting the minimum similarity threshold are returned.
    """

    # Validate inputs
    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    if user_id <= 0:
        raise ValueError("Invalid user ID.")

    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    if not 0 <= min_similarity <= 1:
        raise ValueError("min_similarity must be between 0 and 1.")

    # Step 1: Generate question embedding
    query_embedding = generate_embeddings([question])[0]

    # Step 2: Get ChromaDB collection
    collection = get_collection()

    # Step 3: Count vectors belonging to this user
    user_results = collection.get(
        where={"user_id": int(user_id)},
        include=["metadatas"]
    )

    if not user_results["ids"]:
        return []

    # Step 4: Search only this user's documents
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=min(top_k, len(user_results["ids"])),
        where={"user_id": int(user_id)},
        include=["documents", "metadatas", "distances"]
    )

    retrieved_chunks = []

    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]
    ids = results["ids"][0]

    # Step 5: Filter chunks using similarity
    for i in range(len(documents)):

        metadata = metadatas[i]
        distance = distances[i]
        similarity = 1 - distance

        # Ignore weak matches
        if similarity < min_similarity:
            continue

        retrieved_chunks.append({
            "id": ids[i],
            "chunk_text": documents[i],
            "document_id": metadata["document_id"],
            "user_id": metadata["user_id"],
            "chunk_index": metadata["chunk_index"],
            "detected_language": metadata.get(
                "detected_language", "unknown"
            ),
            "source_type": metadata.get(
                "source_type", "document"
            ),
            "source_number": metadata.get("source_number"),
            "distance": distance,
            "similarity": similarity
        })

    return retrieved_chunks
