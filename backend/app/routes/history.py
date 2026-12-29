"""History endpoints. The {user_id} in the URL must match the logged-in user."""
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pymongo.database import Database

from app.core.dependencies import CurrentUser, ensure_owner, get_current_user
from app.database.mongodb import get_db
from app.schemas.history import HistoryDetail, HistoryPage, HistoryUpdate
from app.schemas.outreach import OutreachType
from app.services import history_service

router = APIRouter(prefix="/history", tags=["History"])

NOT_FOUND = "Record not found."


@router.get("/{user_id}", response_model=HistoryPage)
def list_history(
    user_id: str,
    limit: int = Query(default=10, ge=1, le=50),
    skip: int = Query(default=0, ge=0, le=10_000),
    outreach_type: OutreachType | None = None,
    favorites_only: bool = False,
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> HistoryPage:
    ensure_owner(user_id, current_user)
    return history_service.list_history(db, user_id, limit, skip, outreach_type, favorites_only)


@router.get("/{user_id}/{record_id}", response_model=HistoryDetail)
def get_history_record(
    user_id: str, record_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> HistoryDetail:
    ensure_owner(user_id, current_user)
    record = history_service.get_record(db, user_id, record_id)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return record


@router.patch("/{user_id}/{record_id}", response_model=HistoryDetail)
def update_history_record(
    user_id: str, record_id: str, body: HistoryUpdate,
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> HistoryDetail:
    ensure_owner(user_id, current_user)
    if not body.model_fields_set:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Send at least one field to update.")
    record = history_service.update_record(db, user_id, record_id, body)
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return record


@router.delete("/{user_id}/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_history_record(
    user_id: str, record_id: str,
    current_user: CurrentUser = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> Response:
    ensure_owner(user_id, current_user)
    if not history_service.delete_record(db, user_id, record_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, NOT_FOUND)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
