"""Creating users and checking their passwords."""
from datetime import datetime, timezone

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.core.security import hash_password, verify_password
from app.database.mongodb import USERS
from app.schemas.auth import UserPublic


class EmailAlreadyRegistered(Exception):
    pass


def _public(doc: dict) -> UserPublic:
    return UserPublic(user_id=str(doc["_id"]), name=doc["name"], email=doc["email"], created_at=doc["created_at"])


def create_user(db: Database, name: str, email: str, password: str) -> UserPublic:
    doc = {
        "name": name,
        "email": email.lower(),  # store emails in one case so 'A@x.com' == 'a@x.com'
        "password_hash": hash_password(password),
        "created_at": datetime.now(timezone.utc),
    }
    try:
        result = db[USERS].insert_one(doc)  # the unique index on email rejects duplicates
    except DuplicateKeyError:
        raise EmailAlreadyRegistered(email)
    doc["_id"] = result.inserted_id
    return _public(doc)


# Hashing a dummy password when the email is unknown makes "unknown email" take about as long
# as "wrong password", so an attacker cannot discover registered emails by timing the response.
_DUMMY_HASH = hash_password("timing-equaliser-not-a-real-password")


def authenticate(db: Database, email: str, password: str) -> UserPublic | None:
    doc = db[USERS].find_one({"email": email.lower()})
    if doc is None:
        verify_password(password, _DUMMY_HASH)
        return None
    if not verify_password(password, doc["password_hash"]):
        return None  # same answer for "no such user" and "wrong password"
    return _public(doc)
