"""MongoDB connection and index setup.

One MongoClient is created when the app starts and shared by every request.
MongoClient keeps a pool of connections internally and is thread-safe, so
creating a new client per request would be slow and wasteful.
"""
import logging

from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database

logger = logging.getLogger("mailgenai.db")

USERS = "users"
GENERATIONS = "generations"

_client: MongoClient | None = None
_db: Database | None = None


def connect(uri: str, db_name: str) -> Database:
    """Create the shared client. Does not fail if the server is down yet."""
    global _client, _db
    _client = MongoClient(
        uri,
        serverSelectionTimeoutMS=5000,  # give up after 5 s instead of the default 30 s
        tz_aware=True,                  # return datetimes with timezone (UTC)
        appname="mailgenai",
    )
    _db = _client[db_name]
    return _db


def close() -> None:
    global _client, _db
    if _client is not None:
        _client.close()
    _client, _db = None, None


def get_db() -> Database:
    """FastAPI dependency: hands the shared database object to a route."""
    if _db is None:
        raise RuntimeError("Database not initialised; was the app started with its lifespan?")
    return _db


def ping(db: Database) -> bool:
    """Return True if MongoDB answers a 'ping' command."""
    try:
        db.client.admin.command("ping")
        return True
    except Exception as exc:  # noqa: BLE001 - we only want a yes/no answer here
        logger.warning("MongoDB ping failed: %s", exc)
        return False


def create_indexes(db: Database) -> None:
    """Create indexes once at startup. Re-running is safe (MongoDB skips existing ones)."""
    db[USERS].create_index([("email", ASCENDING)], unique=True, name="uniq_email")

    # History page: "this user's records, newest first".
    db[GENERATIONS].create_index(
        [("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_history"
    )
    # History page filtered by mode.
    db[GENERATIONS].create_index(
        [("user_id", ASCENDING), ("outreach_type", ASCENDING), ("created_at", DESCENDING)],
        name="user_type_history",
    )
    # Duplicate protection: the same user cannot save two records with the same client_request_id.
    db[GENERATIONS].create_index(
        [("user_id", ASCENDING), ("client_request_id", ASCENDING)],
        unique=True,
        partialFilterExpression={"client_request_id": {"$type": "string"}},
        name="uniq_user_client_request",
    )
