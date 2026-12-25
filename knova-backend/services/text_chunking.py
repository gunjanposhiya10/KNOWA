
from database import get_db_connection
from services.text_cleaning import clean_extracted_text
from services.embedding_service import tokenizer, MAX_TOKEN_LENGTH
from psycopg2.extras import execute_values


# ==========================================
# E5 TOKEN-BASED CHUNKING CONFIGURATION
# ==========================================

# Each chunk contains approximately 440 tokens.
# This leaves room for the E5 prefix and special tokens.
CHUNK_SIZE = 440

# Overlap between consecutive chunks, measured in tokens.
OVERLAP = 50

# PostgreSQL batch insertion size
BATCH_SIZE = 500


# ==========================================
# 1. DIVIDE TEXT INTO TOKEN-BASED CHUNKS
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

    # Get token positions and their character positions.
    tokenized = tokenizer(
        text,
        add_special_tokens=False,
        truncation=False,
        return_offsets_mapping=True,
        verbose=False
    )

    offsets = tokenized["offset_mapping"]

    # Ignore invalid or empty token positions.
    offsets = [
        (start, end)
        for start, end in offsets
        if end > start
    ]

    if not offsets:
        return []

    chunks = []

    start_token = 0
    total_tokens = len(offsets)

    while start_token < total_tokens:

        end_token = min(
            start_token + chunk_size,
            total_tokens
        )

        start_char = offsets[start_token][0]
        end_char = offsets[end_token - 1][1]

        # Avoid starting in the middle of a word.
        if start_char > 0 and not text[start_char - 1].isspace():

            while (
                start_char < end_char
                and not text[start_char].isspace()
            ):
                start_char += 1

            while (
                start_char < end_char
                and text[start_char].isspace()
            ):
                start_char += 1

        # Avoid ending in the middle of a word.
        if end_char < len(text) and not text[end_char].isspace():

            while (
                end_char > start_char
                and not text[end_char - 1].isspace()
            ):
                end_char -= 1

        chunk = text[start_char:end_char].strip()

        if chunk:

            # Validate the complete E5 input, including its prefix.
            check_text = f"passage: {chunk}"

            chunk_tokens = tokenizer(
                check_text,
                add_special_tokens=True,
                truncation=False,
                verbose=False
            )["input_ids"]

            if len(chunk_tokens) > MAX_TOKEN_LENGTH:
                raise ValueError(
                    f"Generated chunk contains {len(chunk_tokens)} "
                    f"tokens. Maximum allowed is {MAX_TOKEN_LENGTH}. "
                    "Reduce CHUNK_SIZE."
                )

            chunks.append(chunk)

        if end_token >= total_tokens:
            break

        # Move forward while keeping token overlap.
        next_start = end_token - overlap

        start_token = max(
            next_start,
            start_token + 1
        )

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

        # ======================================
        # GET CLEANED TEXT AND LANGUAGE
        # ======================================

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

        # ======================================
        # PREPARE SOURCE SECTIONS
        # ======================================

        if source_sections:
            sections = source_sections

        else:
            sections = [{
                "source_type": "document",
                "source_number": None,
                "text": cleaned_text
            }]

        chunk_records = []

        chunk_index = 1

        # ======================================
        # GENERATE CHUNKS
        # ======================================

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

                chunk_records.append((
                    document_id,
                    chunk_index,
                    chunk,
                    detected_language or "unknown",
                    source_type,
                    source_number
                ))

                chunk_index += 1

        # ======================================
        # CHECK GENERATED CHUNKS
        # ======================================

        if not chunk_records:
            raise ValueError(
                "No document chunks could be generated."
            )

        # ======================================
        # DELETE OLD CHUNKS
        # ======================================

        cursor.execute(
            """
            DELETE FROM document_chunks
            WHERE document_id = %s
            """,
            (document_id,)
        )

        # ======================================
        # INSERT CHUNKS IN BATCHES
        # ======================================

        insert_query = """
            INSERT INTO document_chunks (
                document_id,
                chunk_index,
                chunk_text,
                detected_language,
                source_type,
                source_number
            )
            VALUES %s
        """

        execute_values(
            cursor,
            insert_query,
            chunk_records,
            page_size=BATCH_SIZE
        )

        connection.commit()

        print(
            f"Successfully created {len(chunk_records)} "
            f"token-based chunks for document {document_id}."
        )

        return len(chunk_records)

    except Exception:

        connection.rollback()
        raise

    finally:

        cursor.close()
        connection.close()
