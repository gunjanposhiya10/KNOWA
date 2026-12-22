
from database import get_db_connection


# Divide text into smaller chunks
def chunk_text(text: str, chunk_size: int = 500, overlap: int = 50):

    if not text or not text.strip():
        return []

    if chunk_size <= 0:
        raise ValueError("Chunk size must be greater than zero.")

    if overlap < 0 or overlap >= chunk_size:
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


# Generate and save document chunks in PostgreSQL
def create_document_chunks(document_id: int):

    connection = get_db_connection()
    cursor = connection.cursor()

    try:

        # Get cleaned text and detected language
        cursor.execute(
            """
            SELECT cleaned_text, detected_language
            FROM document_extractions
            WHERE document_id = %s
            """,
            (document_id,)
        )

        result = cursor.fetchone()

        if not result:
            raise ValueError("Document extraction record not found.")

        cleaned_text, detected_language = result

        if not cleaned_text or not cleaned_text.strip():
            raise ValueError("Cleaned document text is empty.")

        # Generate chunks
        chunks = chunk_text(cleaned_text)

        # Remove old chunks before inserting updated chunks
        cursor.execute(
            """
            DELETE FROM document_chunks
            WHERE document_id = %s
            """,
            (document_id,)
        )

        # Save new chunks
        for index, chunk in enumerate(chunks, start=1):

            cursor.execute(
                """
                INSERT INTO document_chunks
                (document_id, chunk_index, chunk_text, detected_language)
                VALUES (%s, %s, %s, %s)
                """,
                (
                    document_id,
                    index,
                    chunk,
                    detected_language
                )
            )

        connection.commit()

        return len(chunks)

    except Exception:
        connection.rollback()
        raise

    finally:
        cursor.close()
        connection.close()
