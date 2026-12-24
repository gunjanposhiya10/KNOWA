
from database import get_db_connection
from services.text_cleaning import clean_extracted_text


# ==========================================
# CHUNKING CONFIGURATION
# ==========================================

CHUNK_SIZE = 500
OVERLAP = 50


# ==========================================
# 1. DIVIDE TEXT INTO SMALLER CHUNKS
# ==========================================

def chunk_text(
    text: str,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = OVERLAP
):

    if not text or not text.strip():
        return []

    if chunk_size <= 0:
        raise ValueError(
            "Chunk size must be greater than zero."
        )

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError(
            "Overlap must be smaller than chunk size."
        )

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


# ==========================================
# 2. CREATE SOURCE-AWARE DOCUMENT CHUNKS
# ==========================================

def create_document_chunks(
    document_id: int,
    source_sections: list = None
):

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

            raise ValueError(
                "Document extraction record not found."
            )

        cleaned_text, detected_language = result

        if not cleaned_text or not cleaned_text.strip():

            raise ValueError(
                "Cleaned document text is empty."
            )

        # ==========================================
        # PREPARE SOURCE SECTIONS
        # ==========================================

        if source_sections:

            sections = source_sections

        else:

            # Backward-compatible fallback
            sections = [{
                "source_type": "document",
                "source_number": None,
                "text": cleaned_text
            }]

        chunk_records = []

        chunk_index = 1

        # ==========================================
        # GENERATE CHUNKS FOR EACH SOURCE SECTION
        # ==========================================

        for section in sections:

            source_type = section.get(
                "source_type",
                "document"
            )

            source_number = section.get(
                "source_number"
            )

            section_text = clean_extracted_text(
                section.get("text", "")
            )

            if not section_text:
                continue

            section_chunks = chunk_text(
                section_text,
                chunk_size=CHUNK_SIZE,
                overlap=OVERLAP
            )

            for chunk in section_chunks:

                chunk_records.append({
                    "chunk_index": chunk_index,
                    "chunk_text": chunk,
                    "detected_language": (
                        detected_language or "unknown"
                    ),
                    "source_type": source_type,
                    "source_number": source_number
                })

                chunk_index += 1

        # ==========================================
        # CHECK GENERATED CHUNKS
        # ==========================================

        if not chunk_records:

            raise ValueError(
                "No document chunks could be generated."
            )

        # ==========================================
        # DELETE OLD CHUNKS
        # ==========================================

        cursor.execute(
            """
            DELETE FROM document_chunks
            WHERE document_id = %s
            """,
            (document_id,)
        )

        # ==========================================
        # SAVE NEW CHUNKS IN POSTGRESQL
        # ==========================================

        for chunk in chunk_records:

            cursor.execute(
                """
                INSERT INTO document_chunks (
                    document_id,
                    chunk_index,
                    chunk_text,
                    detected_language,
                    source_type,
                    source_number
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    document_id,
                    chunk["chunk_index"],
                    chunk["chunk_text"],
                    chunk["detected_language"],
                    chunk["source_type"],
                    chunk["source_number"]
                )
            )

        connection.commit()

        print(
            "Total source-aware chunks created:",
            len(chunk_records)
        )

        return len(chunk_records)

    except Exception:

        connection.rollback()
        raise

    finally:

        cursor.close()
        connection.close()
