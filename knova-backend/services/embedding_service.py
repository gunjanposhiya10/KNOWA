
from sentence_transformers import SentenceTransformer
from transformers import AutoTokenizer

# ==========================================
# BGE-M3 CONFIGURATION
# ==========================================

MODEL_NAME = "BAAI/bge-m3"
MAX_TOKEN_LENGTH = 8192

# ==========================================
# LOAD MODEL AND TOKENIZER ONLY ONCE
# ==========================================

print("Loading BGE-M3 model...")

model = SentenceTransformer(MODEL_NAME)

print("Loading BGE-M3 tokenizer...")

tokenizer = AutoTokenizer.from_pretrained(MODEL_NAME)

print("BGE-M3 model and tokenizer loaded successfully.")


# ==========================================
# GENERATE EMBEDDINGS
# ==========================================

def generate_embeddings(texts: list[str]):

    """
    Generate normalized 1024-dimensional embeddings
    for the given text chunks.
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
                f"Chunk {index + 1} exceeds "
                f"BGE-M3 token limit!"
            )

    # Generate embeddings using the already-loaded model
    embeddings = model.encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=False
    )

    return embeddings.tolist()
