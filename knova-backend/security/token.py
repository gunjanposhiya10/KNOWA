#it creates a digital access token after a user successfully logs in. KNOWA uses this token to identify the logged-in user when they access protected features.

from datetime import datetime, timedelta, timezone

import jwt

from config import (
    JWT_SECRET_KEY,
    JWT_ALGORITHM,
    ACCESS_TOKEN_EXPIRE_MINUTES
)


# Generate JWT token
def create_access_token(user_id: int):

    expire = datetime.now(timezone.utc) + timedelta(
        minutes=ACCESS_TOKEN_EXPIRE_MINUTES
    )

    payload = {
        "sub": str(user_id),
        "exp": expire
    }

    return jwt.encode(
        payload,
        JWT_SECRET_KEY,
        algorithm=JWT_ALGORITHM
    )


# Verify JWT token
def verify_access_token(token: str):

    payload = jwt.decode(
        token,
        JWT_SECRET_KEY,
        algorithms=[JWT_ALGORITHM]
    )

    user_id = payload.get("sub")

    if user_id is None:
        raise jwt.InvalidTokenError("User ID missing")

    return int(user_id)
