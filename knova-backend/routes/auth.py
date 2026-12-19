
from fastapi import APIRouter, HTTPException, status, Depends
from psycopg2.errors import UniqueViolation

from database import get_db_connection
from schemas.user import UserCreate, UserLogin
from security.password import hash_password, verify_password
from security.token import create_access_token
from security.dependencies import get_current_user


router = APIRouter(
    prefix="/users",
    tags=["Users"]
)


# USER SIGNUP
@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(user: UserCreate):

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        hashed_password = hash_password(user.password)

        cursor.execute(
            """
            INSERT INTO users (full_name, email, password_hash)
            VALUES (%s, %s, %s)
            RETURNING id, full_name, email
            """,
            (user.full_name, user.email, hashed_password)
        )

        new_user = cursor.fetchone()
        conn.commit()

        return {
            "message": "Account created successfully",
            "user": {
                "id": new_user[0],
                "full_name": new_user[1],
                "email": new_user[2]
            }
        }

    except UniqueViolation:
        conn.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email already registered"
        )

    finally:
        cursor.close()
        conn.close()


# USER LOGIN
@router.post("/login")
def login_user(user: UserLogin):

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            SELECT id, email, password_hash
            FROM users
            WHERE email = %s AND is_active = TRUE
            """,
            (user.email,)
        )

        existing_user = cursor.fetchone()

        if not existing_user:
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password"
            )

        if not verify_password(
            user.password,
            existing_user[2]
        ):
            raise HTTPException(
                status_code=401,
                detail="Invalid email or password"
            )

        access_token = create_access_token(existing_user[0])

        return {
            "message": "Login successful",
            "access_token": access_token,
            "token_type": "bearer"
        }

    finally:
        cursor.close()
        conn.close()


# GET LOGGED-IN USER PROFILE
@router.get("/me")
def get_my_profile(
    current_user: dict = Depends(get_current_user)
):
    return {
        "message": "User authenticated successfully",
        "user": current_user
    }
