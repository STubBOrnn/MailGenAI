"""Password hashing and JSON Web Tokens (JWT).

* Passwords are hashed with Argon2 (via pwdlib). We store only the hash.
* After login the server signs a JWT containing the user's id ("sub").
  The browser sends it back in the header  Authorization: Bearer <token>.
  Because only the server knows JWT_SECRET_KEY, nobody can forge a token
  for another user id.
"""
from datetime import datetime, timedelta, timezone

import jwt
from pwdlib import PasswordHash

from app.core.config import settings

_password_hash = PasswordHash.recommended()  # Argon2id with sensible defaults


def hash_password(plain_password: str) -> str:
    return _password_hash.hash(plain_password)


def verify_password(plain_password: str, stored_hash: str) -> bool:
    return _password_hash.verify(plain_password, stored_hash)


def create_access_token(user_id: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,  # subject: whom the token is about
        "iat": now,      # issued at
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),  # expiry
        "type": "access",
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> str | None:
    """Return the user id inside a valid token, or None if it is invalid/expired."""
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],  # never let the token choose its algorithm
            options={"require": ["sub", "exp"]},
        )
    except jwt.InvalidTokenError:
        return None
    if payload.get("type") != "access":
        return None
    return payload["sub"]
