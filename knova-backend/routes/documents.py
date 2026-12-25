
# ==========================================
# DOCUMENT UPLOAD, LISTING, DOWNLOAD,
# PREVIEW, DELETE AND QUESTION-ANSWERING APIs
# ==========================================

import uuid
import mimetypes
import subprocess
import tempfile
import shutil
import hashlib
import time

from pathlib import Path

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    Form,
    HTTPException,
    Depends
)

from fastapi.responses import FileResponse
from pydantic import BaseModel

from psycopg2.errors import UniqueViolation

from database import get_db_connection
from security.dependencies import get_current_user

from services.document_extraction import (
    extract_document_content,
    detect_document_language
)

from services.text_cleaning import clean_extracted_text
from services.text_chunking import create_document_chunks

from services.embedding_service import generate_embeddings

from services.vector_store import (
    store_document_embeddings,
    delete_document_embeddings
)

from services.retrieval_service import retrieve_relevant_chunks
from services.llm_service import generate_answer


# ==========================================
# ROUTER CONFIGURATION
# ==========================================

router = APIRouter(
    prefix="/documents",
    tags=["Documents"]
)

BASE_DIR = Path(__file__).resolve().parent.parent

UPLOAD_DIR = BASE_DIR / "uploads"

PREVIEW_CACHE_DIR = BASE_DIR / "preview_cache"
PREVIEW_CACHE_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {
    ".pdf", ".doc", ".docx",
    ".ppt", ".pptx",
    ".txt", ".jpg", ".jpeg", ".png"
}

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


# ==========================================
# PROCESSING TIME LOGGER
# ==========================================

def log_time(stage, start_time):

    elapsed = time.perf_counter() - start_time

    print(
        f"[KNOWA TIME] {stage}: {elapsed:.2f} seconds"
    )


# ==========================================
# QUESTION-ANSWERING REQUEST MODEL
# ==========================================

class AskQuestionRequest(BaseModel):
    question: str


# ==========================================
# 1. UPLOAD DOCUMENT
# ==========================================

@router.post("/upload", status_code=201)
def upload_document(
    title: str = Form(...),
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):

    total_start = time.perf_counter()

    original_filename = file.filename or "uploaded_file"
    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format"
        )

    # ==========================================
    # READ FILE
    # ==========================================

    file_read_start = time.perf_counter()

    file_content = file.file.read()

    log_time("File reading", file_read_start)

    if not file_content:
        raise HTTPException(
            status_code=400,
            detail="Empty file cannot be uploaded"
        )

    if len(file_content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size exceeds 10 MB limit"
        )

    # ==========================================
    # GENERATE FILE HASH
    # ==========================================

    hash_start = time.perf_counter()

    file_hash = hashlib.sha256(file_content).hexdigest()

    log_time("SHA-256 hash generation", hash_start)

    stored_filename = f"{uuid.uuid4()}{extension}"
    file_path = UPLOAD_DIR / stored_filename

    conn = None
    cursor = None
    document_saved = False

    try:

        UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

        conn = get_db_connection()
        cursor = conn.cursor()

        # ======================================
        # CHECK DUPLICATE DOCUMENT
        # ======================================

        cursor.execute(
            """
            SELECT id
            FROM documents
            WHERE user_id = %s
            AND content_hash = %s
            LIMIT 1
            """,
            (current_user["id"], file_hash)
        )

        existing_document = cursor.fetchone()

        if existing_document:
            raise HTTPException(
                status_code=409,
                detail="This document has already been uploaded."
            )

        # ======================================
        # SAVE PHYSICAL FILE
        # ======================================

        with open(file_path, "wb") as destination:
            destination.write(file_content)

        # ======================================
        # INSERT DOCUMENT INFORMATION
        # ======================================

        cursor.execute(
            """
            INSERT INTO documents (
                user_id,
                title,
                original_filename,
                stored_filename,
                file_path,
                file_type,
                file_size,
                content_hash
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id, title, original_filename,
                      file_type, file_size, uploaded_at
            """,
            (
                current_user["id"],
                title,
                original_filename,
                stored_filename,
                str(file_path),
                extension.lstrip("."),
                len(file_content),
                file_hash
            )
        )

        document = cursor.fetchone()

        conn.commit()
        document_saved = True

    except UniqueViolation:

        if conn:
            conn.rollback()

        if not document_saved and file_path.exists():
            file_path.unlink()

        if cursor:
            cursor.close()

        if conn:
            conn.close()

        file.file.close()

        raise HTTPException(
            status_code=409,
            detail="This document has already been uploaded."
        )

    except HTTPException:

        if conn:
            conn.rollback()

        if not document_saved and file_path.exists():
            file_path.unlink()

        if cursor:
            cursor.close()

        if conn:
            conn.close()

        file.file.close()

        raise

    except Exception as error:

        if conn:
            conn.rollback()

        if not document_saved and file_path.exists():
            file_path.unlink()

        if cursor:
            cursor.close()

        if conn:
            conn.close()

        file.file.close()

        print("Document upload error:", error)

        raise HTTPException(
            status_code=500,
            detail="Document upload failed"
        )

    # ==========================================
    # 2. DOCUMENT TEXT EXTRACTION
    # ==========================================

    extracted_text = None
    cleaned_text = None

    source_sections = []

    extraction_status = "pending"
    error_message = None
    detected_language = "unknown"

    extraction_start = time.perf_counter()

    try:

        extraction_result = extract_document_content(file_path)

        source_sections = extraction_result["sections"]

        extracted_text = extraction_result["text"]

        if extracted_text and extracted_text.strip():

            extraction_status = "completed"

            # ======================================
            # LANGUAGE DETECTION
            # ======================================

            language_start = time.perf_counter()

            detected_language = detect_document_language(
                extracted_text
            )

            log_time("Language detection", language_start)

            # ======================================
            # TEXT CLEANING
            # ======================================

            cleaning_start = time.perf_counter()

            cleaned_text = clean_extracted_text(
                extracted_text
            )

            log_time("Text cleaning", cleaning_start)

        else:

            extraction_status = "empty"

    except Exception as error:

        print("Document extraction failed:", error)

        extraction_status = "failed"
        error_message = str(error)
        detected_language = "unknown"

    log_time("Document extraction stage", extraction_start)

    # ==========================================
    # 3. SAVE EXTRACTION AND CLEANED TEXT
    # ==========================================

    extraction_saved = False

    chunks_created = 0
    chunking_status = "not_started"

    embeddings_stored = 0
    embedding_status = "not_started"

    extraction_save_start = time.perf_counter()

    try:

        cursor.execute(
            """
            INSERT INTO document_extractions (
                document_id,
                extracted_text,
                cleaned_text,
                extraction_status,
                error_message,
                detected_language,
                extracted_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, NOW())

            ON CONFLICT (document_id)
            DO UPDATE SET
                extracted_text = EXCLUDED.extracted_text,
                cleaned_text = EXCLUDED.cleaned_text,
                extraction_status = EXCLUDED.extraction_status,
                error_message = EXCLUDED.error_message,
                detected_language = EXCLUDED.detected_language,
                extracted_at = NOW()
            """,
            (
                document[0],
                extracted_text,
                cleaned_text,
                extraction_status,
                error_message,
                detected_language
            )
        )

        conn.commit()
        extraction_saved = True

    except Exception as error:

        conn.rollback()

        print("Could not save extraction result:", error)

    finally:

        if cursor:
            cursor.close()

        if conn:
            conn.close()

        file.file.close()

    log_time("PostgreSQL extraction save", extraction_save_start)

    # ==========================================
    # 4. AUTOMATIC DOCUMENT CHUNKING
    # ==========================================

    if (
        extraction_saved
        and extraction_status == "completed"
        and cleaned_text
    ):

        chunking_start = time.perf_counter()

        try:

            chunks_created = create_document_chunks(
                document_id=document[0],
                source_sections=source_sections
            )

            chunking_status = "completed"

            print(
                "Total chunks created:",
                chunks_created
            )

        except Exception as error:

            print("Document chunking failed:", error)

            chunking_status = "failed"

        log_time("Document chunking and PostgreSQL storage", chunking_start)

    elif extraction_saved:

        chunking_status = "skipped"

    else:

        chunking_status = "extraction_save_failed"

    # ==========================================
    # 5. GENERATE AND STORE EMBEDDINGS
    # ==========================================

    if chunking_status == "completed":

        chunk_conn = None
        chunk_cursor = None

        try:

            # ======================================
            # FETCH CHUNKS FROM POSTGRESQL
            # ======================================

            fetch_start = time.perf_counter()

            chunk_conn = get_db_connection()
            chunk_cursor = chunk_conn.cursor()

            chunk_cursor.execute(
                """
                SELECT
                    chunk_index,
                    chunk_text,
                    detected_language,
                    source_type,
                    source_number
                FROM document_chunks
                WHERE document_id = %s
                ORDER BY chunk_index
                """,
                (document[0],)
            )

            chunk_rows = chunk_cursor.fetchall()

            chunks = [
                {
                    "chunk_index": row[0],
                    "chunk_text": row[1],
                    "detected_language": row[2] or "unknown",
                    "source_type": row[3] or "document",
                    "source_number": row[4]
                }
                for row in chunk_rows
            ]

            log_time("PostgreSQL chunk fetching", fetch_start)

            if chunks:

                chunk_texts = [
                    chunk["chunk_text"]
                    for chunk in chunks
                ]

                # ======================================
                # GENERATE E5 EMBEDDINGS
                # ======================================

                embedding_start = time.perf_counter()

                embeddings = generate_embeddings(
                    chunk_texts
                )

                log_time("E5 embedding generation", embedding_start)

                # ======================================
                # STORE VECTORS IN CHROMADB
                # ======================================

                storage_start = time.perf_counter()

                embeddings_stored = store_document_embeddings(
                    document_id=document[0],
                    user_id=current_user["id"],
                    chunks=chunks,
                    embeddings=embeddings
                )

                log_time("ChromaDB vector storage", storage_start)

                embedding_status = "completed"

                print(
                    "Total embeddings stored:",
                    embeddings_stored
                )

            else:

                embedding_status = "empty"

        except Exception as error:

            print(
                "Embedding generation/storage failed:",
                error
            )

            embedding_status = "failed"

        finally:

            if chunk_cursor:
                chunk_cursor.close()

            if chunk_conn:
                chunk_conn.close()

    # ==========================================
    # 6. TOTAL PROCESSING TIME
    # ==========================================

    log_time("TOTAL DOCUMENT PROCESSING", total_start)

    # ==========================================
    # 7. UPLOAD RESPONSE
    # ==========================================

    return {
        "message": "Document uploaded successfully",

        "document": {
            "id": document[0],
            "title": document[1],
            "original_filename": document[2],
            "file_type": document[3],
            "file_size": document[4],
            "uploaded_at": document[5],

            "extraction_status": extraction_status,
            "detected_language": detected_language,

            "chunks_created": chunks_created,
            "chunking_status": chunking_status,

            "embeddings_stored": embeddings_stored,
            "embedding_status": embedding_status
        }
    }


# ==========================================
# 8. GET LOGGED-IN USER'S DOCUMENTS
# ==========================================

@router.get("")
def get_my_documents(
    current_user: dict = Depends(get_current_user)
):

    conn = get_db_connection()
    cursor = conn.cursor()

    try:

        cursor.execute(
            """
            SELECT
                id,
                title,
                original_filename,
                file_type,
                file_size,
                uploaded_at
            FROM documents
            WHERE user_id = %s
            ORDER BY uploaded_at DESC
            """,
            (current_user["id"],)
        )

        documents = cursor.fetchall()

        return {
            "total_documents": len(documents),

            "documents": [
                {
                    "id": doc[0],
                    "title": doc[1],
                    "original_filename": doc[2],
                    "file_type": doc[3],
                    "file_size": doc[4],
                    "uploaded_at": doc[5]
                }
                for doc in documents
            ]
        }

    finally:

        cursor.close()
        conn.close()


# ==========================================
# 9. ASK QUESTION ABOUT USER'S DOCUMENTS
# ==========================================

@router.post("/ask")
def ask_question(
    request: AskQuestionRequest,
    current_user: dict = Depends(get_current_user)
):

    question = request.question.strip()

    if not question:

        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    user_id = int(current_user["id"])

    # ==========================================
    # STEP 1: RETRIEVE RELEVANT CHUNKS
    # ==========================================

    try:

        retrieved_chunks = retrieve_relevant_chunks(
            question=question,
            user_id=user_id,
            top_k=5
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except Exception as error:

        print("Document retrieval failed:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to search your documents."
        )

    # ==========================================
    # STEP 2: CHECK RETRIEVAL RESULTS
    # ==========================================

    if not retrieved_chunks:

        return {
            "question": question,
            "answer": "The answer was not found in your uploaded documents.",
            "sources": [],
            "retrieved_chunks": 0
        }

    # ==========================================
    # STEP 3: GENERATE ANSWER USING QWEN
    # ==========================================

    try:

        answer = generate_answer(
            question=question,
            retrieved_chunks=retrieved_chunks
        )

    except Exception as error:

        print("Answer generation failed:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to generate an answer. Please try again."
        )

    # ==========================================
    # STEP 4: GET DOCUMENT DETAILS
    # ==========================================

    document_ids = list({
        int(chunk["document_id"])
        for chunk in retrieved_chunks
    })

    conn = None
    cursor = None

    try:

        conn = get_db_connection()
        cursor = conn.cursor()

        placeholders = ", ".join(
            ["%s"] * len(document_ids)
        )

        cursor.execute(
            f"""
            SELECT
                id,
                title,
                original_filename
            FROM documents
            WHERE user_id = %s
            AND id IN ({placeholders})
            """,
            (user_id, *document_ids)
        )

        document_rows = cursor.fetchall()

        document_details = {
            row[0]: {
                "title": row[1],
                "original_filename": row[2]
            }
            for row in document_rows
        }

    except Exception as error:

        print("Could not fetch source document details:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to fetch source document details."
        )

    finally:

        if cursor:
            cursor.close()

        if conn:
            conn.close()

    # ==========================================
    # STEP 5: PREPARE SOURCE REFERENCES
    # ==========================================

    sources = []
    seen_sources = set()

    for chunk in retrieved_chunks:

        document_id = int(chunk["document_id"])

        if document_id not in document_details:
            continue

        source_type = chunk.get("source_type", "document")
        source_number = chunk.get("source_number")

        source_key = (
            document_id,
            source_type,
            source_number
        )

        if source_key in seen_sources:
            continue

        seen_sources.add(source_key)

        document_info = document_details[document_id]

        if source_number is not None:

            if source_type == "page":
                source_label = f"Page {source_number}"

            elif source_type == "slide":
                source_label = f"Slide {source_number}"

            else:
                source_label = f"Section {source_number}"

        else:

            source_label = "Document"

        sources.append({
            "document_id": document_id,
            "document_title": document_info["title"],
            "original_filename": document_info["original_filename"],
            "source_type": source_type,
            "source_number": source_number,
            "source_label": source_label,
            "similarity": chunk.get("similarity")
        })

    # ==========================================
    # STEP 6: RETURN ANSWER AND SOURCES
    # ==========================================

    return {
        "question": question,
        "answer": answer,
        "sources": sources,
        "retrieved_chunks": len(retrieved_chunks)
    }


# ==========================================
# 10. DOWNLOAD DOCUMENT
# ==========================================

@router.get("/{document_id}/download")
def download_document(
    document_id: int,
    current_user: dict = Depends(get_current_user)
):

    conn = get_db_connection()
    cursor = conn.cursor()

    try:

        cursor.execute(
            """
            SELECT original_filename, file_path
            FROM documents
            WHERE id = %s AND user_id = %s
            """,
            (document_id, current_user["id"])
        )

        document = cursor.fetchone()

        if document is None:

            raise HTTPException(
                status_code=404,
                detail="Document not found"
            )

        original_filename = document[0]
        file_path = Path(document[1])

        if not file_path.is_file():

            raise HTTPException(
                status_code=404,
                detail="Physical document file not found"
            )

        media_type, _ = mimetypes.guess_type(
            original_filename
        )

        if not media_type:
            media_type = "application/octet-stream"

        return FileResponse(
            path=str(file_path),
            filename=original_filename,
            media_type=media_type
        )

    finally:

        cursor.close()
        conn.close()


# ==========================================
# 11. PREVIEW DOCUMENT WITH PDF CACHING
# ==========================================

@router.get("/{document_id}/preview")
def preview_document(
    document_id: int,
    current_user: dict = Depends(get_current_user)
):

    conn = get_db_connection()
    cursor = conn.cursor()

    try:

        cursor.execute(
            """
            SELECT original_filename, file_path
            FROM documents
            WHERE id = %s AND user_id = %s
            """,
            (document_id, current_user["id"])
        )

        document = cursor.fetchone()

        if document is None:

            raise HTTPException(
                status_code=404,
                detail="Document not found"
            )

        file_path = Path(document[1])

    finally:

        cursor.close()
        conn.close()

    allowed_extensions = [
        ".pdf", ".doc", ".docx", ".ppt", ".pptx"
    ]

    extension = file_path.suffix.lower()

    if extension not in allowed_extensions:

        raise HTTPException(
            status_code=400,
            detail="Preview is not supported for this file type."
        )

    if not file_path.is_file():

        raise HTTPException(
            status_code=404,
            detail="Physical document file not found"
        )

    # ==========================================
    # PDF FILES DO NOT REQUIRE CONVERSION
    # ==========================================

    if extension == ".pdf":

        return FileResponse(
            path=str(file_path),
            media_type="application/pdf",
            headers={
                "Content-Disposition": "inline; filename=preview.pdf"
            }
        )

    # ==========================================
    # CHECK CACHE
    # ==========================================

    file_stats = file_path.stat()

    cache_filename = (
        f"{document_id}_{file_stats.st_mtime_ns}_"
        f"{file_stats.st_size}.pdf"
    )

    cached_pdf = PREVIEW_CACHE_DIR / cache_filename

    if cached_pdf.is_file():

        return FileResponse(
            path=str(cached_pdf),
            media_type="application/pdf",
            headers={
                "Content-Disposition": "inline; filename=preview.pdf"
            }
        )

    # ==========================================
    # FIND LIBREOFFICE
    # ==========================================

    soffice = shutil.which("soffice")

    if not soffice:

        possible_paths = [
            Path(r"C:\Program Files\LibreOffice\program\soffice.exe"),
            Path(r"C:\Program Files (x86)\LibreOffice\program\soffice.exe")
        ]

        for possible_path in possible_paths:

            if possible_path.is_file():
                soffice = str(possible_path)
                break

    if not soffice:

        raise HTTPException(
            status_code=500,
            detail="LibreOffice is not installed or could not be found."
        )

    # ==========================================
    # CONVERT AND SAVE PDF IN CACHE
    # ==========================================

    try:

        with tempfile.TemporaryDirectory(
            dir=str(BASE_DIR)
        ) as temp_dir:

            output_dir = Path(temp_dir)

            result = subprocess.run(
                [
                    soffice,
                    "--headless",
                    "--convert-to",
                    "pdf",
                    "--outdir",
                    str(output_dir),
                    str(file_path)
                ],
                capture_output=True,
                text=True,
                timeout=120
            )

            generated_pdf = (
                output_dir / f"{file_path.stem}.pdf"
            )

            if (
                result.returncode != 0
                or not generated_pdf.is_file()
            ):

                print(
                    "LibreOffice error:",
                    result.stderr
                )

                raise HTTPException(
                    status_code=500,
                    detail="Could not convert document to PDF."
                )

            generated_pdf.replace(cached_pdf)

        # Remove older cache versions
        for old_cache in PREVIEW_CACHE_DIR.glob(
            f"{document_id}_*.pdf"
        ):

            if old_cache != cached_pdf:

                try:
                    old_cache.unlink()

                except OSError:
                    pass

        return FileResponse(
            path=str(cached_pdf),
            media_type="application/pdf",
            headers={
                "Content-Disposition": "inline; filename=preview.pdf"
            }
        )

    except subprocess.TimeoutExpired:

        raise HTTPException(
            status_code=504,
            detail="Document conversion timed out."
        )

    except HTTPException:
        raise

    except Exception as error:

        print("Document preview error:", error)

        raise HTTPException(
            status_code=500,
            detail="Unable to generate document preview."
        )


# ==========================================
# 12. DELETE DOCUMENT
# ==========================================

@router.delete("/{document_id}")
def delete_document(
    document_id: int,
    current_user: dict = Depends(get_current_user)
):

    conn = get_db_connection()
    cursor = conn.cursor()

    try:

        cursor.execute(
            """
            SELECT file_path
            FROM documents
            WHERE id = %s AND user_id = %s
            """,
            (document_id, current_user["id"])
        )

        document = cursor.fetchone()

        if document is None:

            raise HTTPException(
                status_code=404,
                detail="Document not found"
            )

        file_path = Path(document[0])

        cursor.execute(
            """
            DELETE FROM documents
            WHERE id = %s AND user_id = %s
            """,
            (document_id, current_user["id"])
        )

        conn.commit()

        # ======================================
        # DELETE VECTORS FROM CHROMADB
        # ======================================

        vector_cleanup_status = "completed"

        try:

            delete_document_embeddings(document_id)

        except Exception as error:

            vector_cleanup_status = "failed"

            print(
                "ChromaDB vector deletion failed:",
                error
            )

        # ======================================
        # DELETE ORIGINAL DOCUMENT
        # ======================================

        if file_path.is_file():
            file_path.unlink()

        # ======================================
        # DELETE CACHED PREVIEW PDFS
        # ======================================

        for cached_pdf in PREVIEW_CACHE_DIR.glob(
            f"{document_id}_*.pdf"
        ):

            try:
                cached_pdf.unlink()

            except OSError as error:

                print(
                    "Could not delete cached preview:",
                    error
                )

        return {
            "message": "Document deleted successfully",
            "document_id": document_id,
            "vector_cleanup_status": vector_cleanup_status
        }

    except Exception:

        conn.rollback()
        raise

    finally:

        cursor.close()
        conn.close()
