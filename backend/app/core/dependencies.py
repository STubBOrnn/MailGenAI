"""FastAPI dependencies: small functions that routes declare with Depends(...).

FastAPI runs them before the route and passes their return values in.
Tests swap them out with app.dependency_overrides.
"""
from dataclasses import dataclass
from datetime import datetime
from functools import lru_cache

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from groq import Groq
from pymongo.database import Database

from app.core.config import settings
from app.core.rate_limit import SlidingWindowRateLimiter
from app.core.security import decode_access_token
from app.database.mongodb import USERS, get_db
from app.services.llm_service import LLMService

bearer_scheme = HTTPBearer(auto_error=False)
generation_limiter = SlidingWindowRateLimiter(settings.generation_rate_limit_per_minute, 60)


@dataclass
class CurrentUser:
    user_id: str
    name: str
    email: str
    created_at: datetime


@lru_cache  # build the Groq client once and reuse it (it keeps an HTTP connection pool)
def _groq_client() -> Groq:
    return Groq(api_key=settings.groq_api_key, timeout=settings.groq_timeout_seconds, max_retries=2)


def get_llm_service() -> LLMService:
    if not settings.groq_api_key:
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, "GROQ_API_KEY is not configured.")
    return LLMService(
        client=_groq_client(),
        model=settings.groq_model,
        temperature=settings.groq_temperature,
        max_completion_tokens=settings.groq_max_completion_tokens,
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Database = Depends(get_db),
) -> CurrentUser:
    """Authentication: who is calling? Reads and verifies the Bearer token."""
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated. Log in and send 'Authorization: Bearer <token>'.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None:
        raise unauthorized
    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        raise unauthorized
    try:
        user = db[USERS].find_one({"_id": ObjectId(user_id)}, {"password_hash": 0})
    except InvalidId:
        raise unauthorized
    if user is None:  # token is valid but the account was deleted
        raise unauthorized
    return CurrentUser(str(user["_id"]), user["name"], user["email"], user["created_at"])


def ensure_owner(path_user_id: str, current_user: CurrentUser) -> None:
    """Authorization: is this caller allowed to touch this user's data?"""
    if path_user_id != current_user.user_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "You can only access your own history.")


def enforce_generation_rate_limit(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    wait_seconds = generation_limiter.check(current_user.user_id)
    if wait_seconds is not None:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many generations. Try again in {wait_seconds} seconds.",
            headers={"Retry-After": str(wait_seconds)},
        )
    return current_user
