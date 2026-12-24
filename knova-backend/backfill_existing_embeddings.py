
from services.embedding_service import generate_embeddings
from services.vector_store import store_document_embeddings
from database import get_db_connection


def backfill_existing_embeddings():

    connection = None
    cursor = None

    total_documents = 0
    total_chunks = 0
    failed_documents = 0

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        # Get all documents that already have chunks
        cursor.execute("""
            SELECT DISTINCT
                d.id,
                d.user_id
            FROM documents d
            INNER JOIN document_chunks c
                ON d.id = c.document_id
            ORDER BY d.id
        """)

        documents = cursor.fetchall()

        print(f"Found {len(documents)} documents to process.")

        # Process one document at a time
        for document_id, user_id in documents:

            try:
                print(f"\nProcessing document ID: {document_id}")

                cursor.execute("""
                    SELECT
                        chunk_index,
                        chunk_text,
                        detected_language,
                        source_type,
                        source_number
                    FROM document_chunks
                    WHERE document_id = %s
                    ORDER BY chunk_index
                """, (document_id,))

                rows = cursor.fetchall()

                chunks = []

                for row in rows:
                    chunks.append({
                        "chunk_index": row[0],
                        "chunk_text": row[1],
                        "detected_language": row[2] or "unknown",
                        "source_type": row[3] or "document",
                        "source_number": row[4]
                    })

                if not chunks:
                    print("No chunks found. Skipping.")
                    continue

                # Generate embeddings for existing chunks
                texts = [
                    chunk["chunk_text"]
                    for chunk in chunks
                ]

                embeddings = generate_embeddings(texts)

                # Store embeddings with user and source metadata
                stored_count = store_document_embeddings(
                    document_id=document_id,
                    user_id=user_id,
                    chunks=chunks,
                    embeddings=embeddings
                )

                total_documents += 1
                total_chunks += stored_count

                print(
                    f"Successfully updated {stored_count} chunks "
                    f"for document ID {document_id}."
                )

            except Exception as error:
                failed_documents += 1
                print(
                    f"Error processing document ID {document_id}: {error}"
                )

        print("\n========== BACKFILL SUMMARY ==========")
        print(f"Successfully processed documents: {total_documents}")
        print(f"Successfully stored chunks: {total_chunks}")
        print(f"Failed documents: {failed_documents}")
        print("======================================")

    except Exception as error:
        print(f"Backfill process failed: {error}")

    finally:
        if cursor:
            cursor.close()

        if connection:
            connection.close()


if __name__ == "__main__":
    backfill_existing_embeddings()
