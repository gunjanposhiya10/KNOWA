
# Document upload, listing, download and delete APIs

import uuid
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from fastapi.responses import FileResponse

from database import get_db_connection
from security.dependencies import get_current_user


router = APIRouter(
    prefix="/documents",
    tags=["Documents"]


)


BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"

ALLOWED_EXTENSIONS = {
    ".pdf", ".doc", ".docx",
    ".ppt", ".pptx",
    ".txt", ".jpg", ".jpeg", ".png"
}

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB


# ==========================================
# 1. UPLOAD DOCUMENT
# ==========================================

@router.post("/upload", status_code=201)
def upload_document(
    title: str = Form(...),
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):

    extension = Path(file.filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file format"
        )

    file_content = file.file.read()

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

    stored_filename = f"{uuid.uuid4()}{extension}"
    file_path = UPLOAD_DIR / stored_filename

    conn = None
    cursor = None

    try:
        with open(file_path, "wb") as destination:
            destination.write(file_content)

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO documents (
                user_id,
                title,
                original_filename,
                stored_filename,
                file_path,
                file_type,
                file_size
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id, title, original_filename,
                      file_type, file_size, uploaded_at
            """,
            (
                current_user["id"],
                title,
                file.filename,
                stored_filename,
                str(file_path),
                extension.lstrip("."),
                len(file_content)
            )
        )

        document = cursor.fetchone()
        conn.commit()

        return {
            "message": "Document uploaded successfully",
            "document": {
                "id": document[0],
                "title": document[1],
                "original_filename": document[2],
                "file_type": document[3],
                "file_size": document[4],
                "uploaded_at": document[5]
            }
        }

    except Exception:
        if conn:
            conn.rollback()

        if file_path.exists():
            file_path.unlink()

        raise HTTPException(
            status_code=500,
            detail="Document upload failed"
        )

    finally:
        if cursor:
            cursor.close()

        if conn:
            conn.close()

        file.file.close()


# ==========================================
# 2. GET LOGGED-IN USER'S DOCUMENTS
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
            SELECT id, title, original_filename,
                   file_type, file_size, uploaded_at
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
# 3. DOWNLOAD DOCUMENT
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

        file_path = Path(document[1])

        if not file_path.is_file():
            raise HTTPException(
                status_code=404,
                detail="Physical document file not found"
            )

        return FileResponse(
            path=file_path,
            filename=document[0],
            media_type="application/octet-stream"
        )

    finally:
        cursor.close()
        conn.close()


# ==========================================
# 4. DELETE DOCUMENT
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

        if file_path.is_file():
            file_path.unlink()

        return {
            "message": "Document deleted successfully",
            "document_id": document_id
        }

    except Exception:
        conn.rollback()
        raise

    finally:
        cursor.close()
        conn.close()
