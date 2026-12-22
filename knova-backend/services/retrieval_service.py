
# Retrieve relevant document chunks from ChromaDB

from services.embedding_service import generate_embeddings
from services.vector_store import get_collection


def retrieve_relevant_chunks(
    question: str,
    document_id: int,
    top_k: int = 5
):
    """
    Retrieve the most relevant chunks for a user's question.

    question: User's question
    document_id: ID of the uploaded document
    top_k: Number of relevant chunks to retrieve
    """

    if not question or not question.strip():
        raise ValueError("Question cannot be empty.")

    if top_k <= 0:
        raise ValueError("top_k must be greater than zero.")

    # Step 1: Convert the question into an embedding
    query_embedding = generate_embeddings([question])[0]

    # Step 2: Get ChromaDB collection
    collection = get_collection()

    # Step 3: Search for similar chunks
    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k,
        where={"document_id": int(document_id)},
        include=[
            "documents",
            "metadatas",
            "distances"
        ]
    )

    # Step 4: Prepare retrieved results
    retrieved_chunks = []

    documents = results["documents"][0]
    metadatas = results["metadatas"][0]
    distances = results["distances"][0]
    ids = results["ids"][0]

    for i in range(len(documents)):

        distance = distances[i]

        retrieved_chunks.append({
            "id": ids[i],
            "chunk_text": documents[i],
            "document_id": metadatas[i]["document_id"],
            "chunk_index": metadatas[i]["chunk_index"],
            "detected_language": metadatas[i]["detected_language"],
            "distance": distance,
            "similarity": 1 - distance
        })

    return retrieved_chunks
