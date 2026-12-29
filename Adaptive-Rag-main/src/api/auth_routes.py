"""Authentication endpoints for the Adaptive RAG clients."""

import logging
import os
import secrets
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from typing import Optional

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from dotenv import load_dotenv
from fastapi import APIRouter, Header, HTTPException, status
from pydantic import BaseModel, Field, field_validator

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

database_path = Path(
    os.getenv(
        "AUTH_DATABASE_PATH",
        str(PROJECT_ROOT / "Agentic-BFF-main" / "users.db"),
    )
).expanduser()
if not database_path.is_absolute():
    database_path = PROJECT_ROOT / database_path
database_path.parent.mkdir(parents=True, exist_ok=True)

configured_jwt_secret = os.getenv("AUTH_JWT_SECRET")
if not configured_jwt_secret:
    logger.warning(
        "AUTH_JWT_SECRET is unset; generated a temporary key. "
        "Existing JWTs will expire when the backend restarts."
    )
JWT_SECRET = configured_jwt_secret or secrets.token_urlsafe(32)

API_TOKEN_TTL_SECONDS = 3600
password_hasher = PasswordHasher()
api_tokens: dict[str, float] = {}
router = APIRouter(prefix="/api", tags=["authentication"])


class UserCredentials(BaseModel):
    """Credentials submitted for account creation or login."""

    username: str = Field(min_length=1, max_length=128)
    password: str = Field(min_length=1, max_length=1024)

    @field_validator("username", "password")
    @classmethod
    def strip_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("must not be blank")
        return value


def _initialize_database() -> None:
    try:
        with closing(sqlite3.connect(database_path, timeout=10)) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    username TEXT PRIMARY KEY,
                    password_hash TEXT NOT NULL
                )
                """
            )
            connection.commit()
    except sqlite3.Error as exc:
        logger.exception("Could not initialize the authentication database")
        raise RuntimeError("Could not initialize the authentication database") from exc


def _prune_expired_tokens(now: float) -> None:
    for token, expires_at in list(api_tokens.items()):
        if expires_at <= now:
            api_tokens.pop(token, None)


def _require_api_token(api_token: Optional[str]) -> None:
    if api_token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API token",
        )
    _prune_expired_tokens(time.monotonic())
    if api_token not in api_tokens:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired API token",
        )


_initialize_database()


@router.post("/init")
def init_authentication() -> dict:
    """Issue a process-local token for signup and login requests."""
    now = time.monotonic()
    _prune_expired_tokens(now)
    api_token = secrets.token_urlsafe(32)
    api_tokens[api_token] = now + API_TOKEN_TTL_SECONDS
    return {"api_token": api_token, "jwt": None}


@router.post("/create_user")
def create_user(
    credentials: UserCredentials,
    api_token: Optional[str] = Header(default=None, alias="X-API-TOKEN"),
) -> dict:
    """Create an account with an Argon2 password hash."""
    _require_api_token(api_token)
    password_hash = password_hasher.hash(credentials.password)

    try:
        with closing(sqlite3.connect(database_path, timeout=10)) as connection:
            connection.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (credentials.username, password_hash),
            )
            connection.commit()
    except sqlite3.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already exists",
        ) from exc
    except sqlite3.Error as exc:
        logger.exception("Could not create user")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not create user",
        ) from exc

    return {"status": "created"}


@router.post("/login")
def login(
    credentials: UserCredentials,
    api_token: Optional[str] = Header(default=None, alias="X-API-TOKEN"),
) -> dict:
    """Verify credentials and issue an HS256 JWT valid for one hour."""
    _require_api_token(api_token)

    try:
        with closing(sqlite3.connect(database_path, timeout=10)) as connection:
            row = connection.execute(
                "SELECT password_hash FROM users WHERE username = ?",
                (credentials.username,),
            ).fetchone()
    except sqlite3.Error as exc:
        logger.exception("Could not read the authentication database")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Could not authenticate user",
        ) from exc

    if row is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    try:
        password_hasher.verify(row[0], credentials.password)
    except VerificationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        ) from exc

    token = jwt.encode(
        {"sub": credentials.username, "exp": int(time.time()) + 3600},
        JWT_SECRET,
        algorithm="HS256",
    )
    return {"api_token": None, "jwt": token}
