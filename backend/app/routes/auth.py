"""POST /auth/register, POST /auth/login, GET /auth/me"""
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.database import Database

from app.core.config import settings
from app.core.dependencies import CurrentUser, get_current_user
from app.core.security import create_access_token
from app.database.mongodb import get_db
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserPublic
from app.services.user_service import EmailAlreadyRegistered, authenticate, create_user

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserPublic, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, db: Database = Depends(get_db)) -> UserPublic:
    try:
        return create_user(db, body.name, body.email, body.password)
    except EmailAlreadyRegistered:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists.")


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Database = Depends(get_db)) -> TokenResponse:
    user = authenticate(db, body.email, body.password)
    if user is None:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Incorrect email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return TokenResponse(
        access_token=create_access_token(user.user_id),
        expires_in_minutes=settings.access_token_expire_minutes,
        user=user,
    )


@router.get("/me", response_model=UserPublic)
def me(current_user: CurrentUser = Depends(get_current_user)) -> UserPublic:
    return UserPublic(
        user_id=current_user.user_id, name=current_user.name,
        email=current_user.email, created_at=current_user.created_at,
    )
