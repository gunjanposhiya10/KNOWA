
from sentence_transformers import SentenceTransformer
from transformers import AutoTokenizer
import torch
import os


# ==========================================
# MULTILINGUAL E5 CONFIGURATION
# ==========================================

MODEL_NAME = "intfloat/multilingual-e5-small"

MAX_TOKEN_LENGTH = 512

BATCH_SIZE = 4


# ==========================================
# CPU OPTIMIZATION
# ==========================================

DEVICE = "cpu"

CPU_CORES = os.cpu_count() or 4
TORCH_THREADS = 4

torch.set_num_threads(TORCH_THREADS)
torch.set_num_interop_threads(1)

print(f"E5 device: {DEVICE}")
print(f"CPU cores available: {CPU_CORES}")
print(f"PyTorch threads: {TORCH_THREADS}")


# ==========================================
# LOAD MODEL AND TOKENIZER ONLY ONCE
# ==========================================

print("Loading multilingual-e5-small model...")

model = SentenceTransformer(
    MODEL_NAME,
    device=DEVICE
)

model.max_seq_length = MAX_TOKEN_LENGTH

print("Loading E5 tokenizer...")

tokenizer = AutoTokenizer.from_pretrained(
    MODEL_NAME,
    use_fast=True
)

print("Multilingual E5 model and tokenizer loaded successfully.")


# ==========================================
# GENERATE EMBEDDINGS
# ==========================================

def generate_embeddings(
    texts: list[str],
    input_type: str = "passage"
):
    """
    Generate normalized 384-dimensional embeddings
    using multilingual-e5-small on CPU.

    input_type:
        passage = document chunks
        query   = user questions
    """

    if input_type not in ("passage", "query"):
        raise ValueError(
            "input_type must be 'passage' or 'query'."
        )

    if not texts:
        return []

    # Remove empty text
    texts = [
        text.strip()
        for text in texts
        if text and text.strip()
    ]

    if not texts:
        return []

    # ======================================
    # ADD E5 PREFIXES
    # ======================================

    prefixed_texts = [
        f"{input_type}: {text}"
        for text in texts
    ]

    # ======================================
    # TOKEN LENGTH VALIDATION
    # ======================================

    tokenized = tokenizer(
        prefixed_texts,
        add_special_tokens=True,
        truncation=False,
        padding=False,
        verbose=False
    )

    token_counts = [
        len(tokens)
        for tokens in tokenized["input_ids"]
    ]

    for index, token_count in enumerate(token_counts):

        if token_count > MAX_TOKEN_LENGTH:
            raise ValueError(
                f"Text {index + 1} has {token_count} tokens. "
                f"Maximum allowed is {MAX_TOKEN_LENGTH}. "
                "Reduce the document chunk size."
            )

    print(
        f"Generating E5 embeddings for {len(texts)} "
        f"{input_type} texts..."
    )

    # ======================================
    # CPU BATCH EMBEDDING GENERATION
    # ======================================

    with torch.inference_mode():

        embeddings = model.encode(
            prefixed_texts,
            batch_size=BATCH_SIZE,
            normalize_embeddings=True,
            show_progress_bar=True,
            convert_to_numpy=True,
            device=DEVICE
        )

    print("E5 embedding generation completed.")

    # Validate embedding dimensions
    if embeddings.shape[1] != 384:
        raise ValueError(
            f"Expected 384 dimensions, received "
            f"{embeddings.shape[1]}."
        )

    return embeddings.tolist()
