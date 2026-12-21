
def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50):
    """
    Divide cleaned text into smaller chunks.

    chunk_size: Maximum words in each chunk.
    overlap: Number of repeated words between chunks.
    """

    if not text or not text.strip():
        return []

    if overlap >= chunk_size:
        raise ValueError("Overlap must be smaller than chunk size.")

    words = text.split()
    chunks = []

    start = 0

    while start < len(words):
        end = start + chunk_size

        chunk = " ".join(words[start:end])
        chunks.append(chunk)

        if end >= len(words):
            break

        start = end - overlap

    return chunks
