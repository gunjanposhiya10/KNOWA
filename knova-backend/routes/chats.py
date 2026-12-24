
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from database import get_db_connection
from security.dependencies import get_current_user
from services.retrieval_service import retrieve_relevant_chunks
from services.llm_service import generate_answer


router = APIRouter(prefix="/chats", tags=["Chats"])


# ==========================================
# REQUEST MODEL
# ==========================================

class ChatQuestionRequest(BaseModel):
    question: str


# ==========================================
# CREATE CHAT TABLES
# ==========================================

def ensure_chat_tables():
    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS chat_sessions (
                id SERIAL PRIMARY KEY,
                user_id INTEGER NOT NULL
                    REFERENCES users(id) ON DELETE CASCADE,
                title TEXT NOT NULL DEFAULT 'New Chat',
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS chat_messages (
                id SERIAL PRIMARY KEY,
                chat_id INTEGER NOT NULL
                    REFERENCES chat_sessions(id) ON DELETE CASCADE,
                role VARCHAR(20) NOT NULL
                    CHECK (role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_chat_sessions_user_updated
            ON chat_sessions(user_id, updated_at DESC)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_chat_messages_chat_id
            ON chat_messages(chat_id, id)
        """)

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        cursor.close()
        conn.close()


# ==========================================
# CREATE NEW CHAT
# ==========================================

@router.post("")
def create_chat(current_user: dict = Depends(get_current_user)):

    ensure_chat_tables()

    user_id = int(current_user["id"])

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO chat_sessions (user_id, title)
            VALUES (%s, %s)
            RETURNING id, title, created_at, updated_at
        """, (user_id, "New Chat"))

        chat = cursor.fetchone()
        conn.commit()

        return {
            "id": chat[0],
            "title": chat[1],
            "created_at": chat[2],
            "updated_at": chat[3]
        }

    except Exception:
        conn.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to create a new chat."
        )

    finally:
        cursor.close()
        conn.close()


# ==========================================
# GET ALL RECENT CHATS
# ==========================================

@router.get("")
def get_chats(current_user: dict = Depends(get_current_user)):

    ensure_chat_tables()

    user_id = int(current_user["id"])

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT
                cs.id,
                cs.title,
                cs.created_at,
                cs.updated_at,
                COUNT(cm.id) AS message_count
            FROM chat_sessions cs
            LEFT JOIN chat_messages cm
                ON cs.id = cm.chat_id
            WHERE cs.user_id = %s
            GROUP BY cs.id
            ORDER BY cs.updated_at DESC
        """, (user_id,))

        chats = cursor.fetchall()

        return {
            "chats": [
                {
                    "id": chat[0],
                    "title": chat[1],
                    "created_at": chat[2],
                    "updated_at": chat[3],
                    "message_count": chat[4]
                }
                for chat in chats
            ]
        }

    finally:
        cursor.close()
        conn.close()


# ==========================================
# GET ONE CHAT WITH ALL MESSAGES
# ==========================================

@router.get("/{chat_id}")
def get_chat(
    chat_id: int,
    current_user: dict = Depends(get_current_user)
):

    ensure_chat_tables()

    user_id = int(current_user["id"])

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT id, title, created_at, updated_at
            FROM chat_sessions
            WHERE id = %s AND user_id = %s
        """, (chat_id, user_id))

        chat = cursor.fetchone()

        if not chat:
            raise HTTPException(
                status_code=404,
                detail="Chat not found."
            )

        cursor.execute("""
            SELECT id, role, content, created_at
            FROM chat_messages
            WHERE chat_id = %s
            ORDER BY id ASC
        """, (chat_id,))

        messages = cursor.fetchall()

        return {
            "chat": {
                "id": chat[0],
                "title": chat[1],
                "created_at": chat[2],
                "updated_at": chat[3]
            },
            "messages": [
                {
                    "id": message[0],
                    "role": message[1],
                    "content": message[2],
                    "created_at": message[3]
                }
                for message in messages
            ]
        }

    finally:
        cursor.close()
        conn.close()


# ==========================================
# SEND QUESTION AND SAVE CONVERSATION
# ==========================================

@router.post("/{chat_id}/messages")
def send_chat_message(
    chat_id: int,
    request: ChatQuestionRequest,
    current_user: dict = Depends(get_current_user)
):

    ensure_chat_tables()

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Please enter a question."
        )

    user_id = int(current_user["id"])

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        # Check whether this chat belongs to the logged-in user.
        cursor.execute("""
            SELECT id, title
            FROM chat_sessions
            WHERE id = %s AND user_id = %s
        """, (chat_id, user_id))

        chat = cursor.fetchone()

        if not chat:
            raise HTTPException(
                status_code=404,
                detail="Chat not found."
            )

        # ======================================
        # GET PREVIOUS CONVERSATION HISTORY
        # ======================================

        cursor.execute("""
            SELECT role, content
            FROM chat_messages
            WHERE chat_id = %s
            ORDER BY id DESC
            LIMIT 10
        """, (chat_id,))

        previous_messages = cursor.fetchall()

        # Reverse messages so they are in chronological order.
        conversation_history = [
            {
                "role": message[0],
                "content": message[1]
            }
            for message in reversed(previous_messages)
        ]

        # ======================================
        # RETRIEVE RELEVANT DOCUMENT CHUNKS
        # ======================================

        try:
            retrieved_chunks = retrieve_relevant_chunks(
                question=question,
                user_id=user_id,
                top_k=5
            )

        except Exception:
            raise HTTPException(
                status_code=500,
                detail="Unable to search your documents. Please try again."
            )

        # ======================================
        # GENERATE ANSWER USING HISTORY + CONTEXT
        # ======================================

        try:
            answer = generate_answer(
                question=question,
                retrieved_chunks=retrieved_chunks,
                conversation_history=conversation_history
            )

        except Exception:
            raise HTTPException(
                status_code=500,
                detail="Unable to generate an answer. Please try again."
            )

        # ======================================
        # SAVE USER MESSAGE
        # ======================================

        cursor.execute("""
            INSERT INTO chat_messages (chat_id, role, content)
            VALUES (%s, %s, %s)
            RETURNING id, created_at
        """, (chat_id, "user", question))

        user_message = cursor.fetchone()

        # ======================================
        # SAVE ASSISTANT MESSAGE
        # ======================================

        cursor.execute("""
            INSERT INTO chat_messages (chat_id, role, content)
            VALUES (%s, %s, %s)
            RETURNING id, created_at
        """, (chat_id, "assistant", answer))

        assistant_message = cursor.fetchone()

        # ======================================
        # UPDATE CHAT TITLE AND TIME
        # ======================================

        if chat[1] == "New Chat":
            title = question[:60]

            cursor.execute("""
                UPDATE chat_sessions
                SET title = %s,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s AND user_id = %s
            """, (title, chat_id, user_id))

        else:
            cursor.execute("""
                UPDATE chat_sessions
                SET updated_at = CURRENT_TIMESTAMP
                WHERE id = %s AND user_id = %s
            """, (chat_id, user_id))

        conn.commit()

        return {
            "chat_id": chat_id,
            "question": question,
            "answer": answer,
            "messages": [
                {
                    "id": user_message[0],
                    "role": "user",
                    "content": question,
                    "created_at": user_message[1]
                },
                {
                    "id": assistant_message[0],
                    "role": "assistant",
                    "content": answer,
                    "created_at": assistant_message[1]
                }
            ]
        }

    except HTTPException:
        conn.rollback()
        raise

    except Exception:
        conn.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to save the chat message."
        )

    finally:
        cursor.close()
        conn.close()


# ==========================================
# DELETE CHAT
# ==========================================

@router.delete("/{chat_id}")
def delete_chat(
    chat_id: int,
    current_user: dict = Depends(get_current_user)
):

    user_id = int(current_user["id"])

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            DELETE FROM chat_sessions
            WHERE id = %s AND user_id = %s
            RETURNING id
        """, (chat_id, user_id))

        deleted_chat = cursor.fetchone()

        if not deleted_chat:
            raise HTTPException(
                status_code=404,
                detail="Chat not found."
            )

        conn.commit()

        return {
            "message": "Chat deleted successfully.",
            "chat_id": deleted_chat[0]
        }

    except HTTPException:
        conn.rollback()
        raise

    except Exception:
        conn.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to delete chat."
        )

    finally:
        cursor.close()
        conn.close()
