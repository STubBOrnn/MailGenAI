"""Read, update and delete a user's saved generations.

Every query includes {"user_id": ...}. That single filter is what keeps one
user's records invisible to everybody else, even if a record id leaks.
"""
from datetime import datetime, timezone
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import DESCENDING, ReturnDocument
from pymongo.database import Database

from app.database.mongodb import GENERATIONS
from app.schemas.history import HistoryDetail, HistoryItem, HistoryPage, HistoryUpdate
from app.schemas.outreach import OutreachType, TokenUsage

# Fields needed for the history list. Leaving out the big "input" object makes the page lighter.
LIST_PROJECTION = {"input.sender_background": 0, "input.relevant_experience": 0, "input.additional_context": 0}


def _to_object_id(record_id: str) -> ObjectId | None:
    try:
        return ObjectId(record_id)
    except (InvalidId, TypeError):
        return None


def _to_item(doc: dict[str, Any]) -> HistoryItem:
    return HistoryItem(
        record_id=str(doc["_id"]),
        outreach_type=doc["outreach_type"],
        recipient_name=doc["input"]["recipient_name"],
        recipient_company=doc["input"].get("recipient_company"),
        subject=doc["output"]["subject"],
        content=doc["output"]["content"],
        edited_content=doc.get("edited_content"),
        is_favorite=doc.get("is_favorite", False),
        tone=doc["input"]["tone"],
        model=doc["llm"]["model"],
        prompt_version=doc["prompt"]["version"],
        usage=TokenUsage(**doc["llm"]["usage"]),
        warnings=doc["output"].get("warnings", []),
        created_at=doc["created_at"],
        updated_at=doc["updated_at"],
    )


def list_history(
    db: Database, user_id: str, limit: int, skip: int,
    outreach_type: OutreachType | None = None, favorites_only: bool = False,
) -> HistoryPage:
    query: dict[str, Any] = {"user_id": user_id}
    if outreach_type is not None:
        query["outreach_type"] = outreach_type.value
    if favorites_only:
        query["is_favorite"] = True

    cursor = (
        db[GENERATIONS]
        .find(query, LIST_PROJECTION)
        .sort([("created_at", DESCENDING), ("_id", DESCENDING)])  # _id breaks ties
        .skip(skip)
        .limit(limit)
    )
    items = [_to_item(doc) for doc in cursor]
    total = db[GENERATIONS].count_documents(query)
    return HistoryPage(items=items, total=total, limit=limit, skip=skip, has_more=skip + len(items) < total)


def get_record(db: Database, user_id: str, record_id: str) -> HistoryDetail | None:
    oid = _to_object_id(record_id)
    if oid is None:
        return None
    doc = db[GENERATIONS].find_one({"_id": oid, "user_id": user_id})
    if doc is None:
        return None
    return HistoryDetail(**_to_item(doc).model_dump(), input=doc["input"])


def update_record(db: Database, user_id: str, record_id: str, changes: HistoryUpdate) -> HistoryDetail | None:
    oid = _to_object_id(record_id)
    if oid is None:
        return None
    updates = changes.model_dump(exclude_unset=True)  # only fields the client actually sent
    updates["updated_at"] = datetime.now(timezone.utc)
    doc = db[GENERATIONS].find_one_and_update(
        {"_id": oid, "user_id": user_id},
        {"$set": updates},
        return_document=ReturnDocument.AFTER,
    )
    if doc is None:
        return None
    return HistoryDetail(**_to_item(doc).model_dump(), input=doc["input"])


def delete_record(db: Database, user_id: str, record_id: str) -> bool:
    oid = _to_object_id(record_id)
    if oid is None:
        return False
    result = db[GENERATIONS].delete_one({"_id": oid, "user_id": user_id})
    return result.deleted_count == 1
