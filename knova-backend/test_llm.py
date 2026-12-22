
from services.retrieval_service import retrieve_relevant_chunks
from services.llm_service import generate_answer


# Enter document ID
document_id = int(input("Enter Document ID: "))

# Enter user's question
question = input("Ask your question: ")

# Step 1: Retrieve relevant chunks
print("\nRetrieving relevant chunks...")

retrieved_chunks = retrieve_relevant_chunks(
    question=question,
    document_id=document_id,
    top_k=5
)

print("\nTotal chunks retrieved:", len(retrieved_chunks))

# Step 2: Generate answer using Qwen
print("\nGenerating answer using Qwen...")

answer = generate_answer(
    question=question,
    retrieved_chunks=retrieved_chunks
)

# Step 3: Display answer
print("\n========== KNOWA ANSWER ==========")
print(answer)
print("==================================")
