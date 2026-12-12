from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

from .config import settings
from .observability import AUTH_FAILURES

__all__ = [
    "ALGORITHM",
    "create_access_token",
    "get_current_user",
    "get_current_user_optional",
    "get_password_hash",
    "settings",
    "verify_password",
]

ALGORITHM = "HS256"

_hasher = PasswordHasher()
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="login", auto_error=False)


def verify_password(plain_password: str, hashed_password: str | None) -> bool:
    if not hashed_password:
        return False
    try:
        return _hasher.verify(hashed_password, plain_password)
    except (VerificationError, InvalidHashError):
        return False


def get_password_hash(password: str) -> str:
    return _hasher.hash(password)


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    expire = datetime.now(UTC) + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    return jwt.encode({**data, "exp": expire}, settings.secret_key, algorithm=ALGORITHM)


def _decode_email(token: str) -> str | None:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        AUTH_FAILURES.labels(reason="expired_token").inc()
        return None
    except jwt.InvalidTokenError:
        AUTH_FAILURES.labels(reason="invalid_token").inc()
        return None
    return payload.get("sub")


async def get_current_user(token: Annotated[str | None, Depends(oauth2_scheme)]):
    if not token:
        AUTH_FAILURES.labels(reason="missing_token").inc()
    email = _decode_email(token) if token else None
    if not email:
        raise HTTPException(
            status_code=401,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return {"email": email}


async def get_current_user_optional(token: Annotated[str | None, Depends(oauth2_scheme)] = None):
    email = _decode_email(token) if token else None
    return {"email": email} if email else None
