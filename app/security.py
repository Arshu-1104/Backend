from datetime import datetime, timedelta, timezone
from dataclasses import dataclass
from uuid import uuid4

import jwt
from pwdlib import PasswordHash

from app.config import get_settings

password_hash = PasswordHash.recommended()
ALGORITHM = "HS256"


@dataclass(frozen=True)
class AccessTokenClaims:
    user_id: str
    token_id: str
    expires_at: datetime


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


def create_access_token(user_id: str) -> tuple[str, int]:
    expires_in = get_settings().jwt_expire_minutes * 60
    expires = datetime.now(timezone.utc) + timedelta(seconds=expires_in)
    token_id = str(uuid4())
    token = jwt.encode(
        {"sub": user_id, "jti": token_id, "exp": expires, "iat": datetime.now(timezone.utc)},
        get_settings().jwt_secret,
        algorithm=ALGORITHM,
    )
    return token, expires_in


def decode_access_token(token: str) -> AccessTokenClaims:
    payload = jwt.decode(
        token,
        get_settings().jwt_secret,
        algorithms=[ALGORITHM],
        options={"require": ["sub", "jti", "exp"]},
    )
    subject = payload.get("sub")
    token_id = payload.get("jti")
    expiration = payload.get("exp")
    if (
        not isinstance(subject, str)
        or not subject
        or not isinstance(token_id, str)
        or not token_id
        or not isinstance(expiration, (int, float))
    ):
        raise jwt.InvalidTokenError("Token claims are invalid")
    return AccessTokenClaims(
        user_id=subject,
        token_id=token_id,
        expires_at=datetime.fromtimestamp(expiration, timezone.utc),
    )
