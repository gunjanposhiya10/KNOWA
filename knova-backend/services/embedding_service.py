
from sentence_transformers import SentenceTransformer
from transformers import AutoTokenizer

# BGE-M3 model name
MODEL_NAME = "BAAI/bge-m3"

# Load model only once
model = SentenceTransformer(MODEL_NAME)

# Load tokenizer
tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

# Maximum token limit
MAX_TOKEN_LENGTH = 8192


def generate_embeddings(texts: list[str]):

    """
    Generate embeddings for text chunks.

    Each chunk is converted into a 1024-dimensional vector.
    Checks token count before generating embeddings.
    """

    if not texts:
        return []

    # Check token count of each chunk
    for index, text in enumerate(texts):

        tokens = tokenizer.encode(
            text,
            add_special_tokens=True,
            truncation=False
        )

        token_count = len(tokens)

        print(f"Chunk {index + 1}: {token_count} tokens")

        if token_count > MAX_TOKEN_LENGTH:
            raise ValueError(
                f"Chunk {index + 1} exceeds BGE-M3 token limit!"
            )

    # Generate embeddings
    embeddings = model.encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=False
    )

    return embeddings.tolist()
