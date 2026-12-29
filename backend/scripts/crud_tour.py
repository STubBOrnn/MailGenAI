"""A guided tour of MongoDB CRUD, filtering, sorting, pagination, indexing and aggregation (Chapter 10).

From the backend/ folder:   python scripts/crud_tour.py
Uses a throw-away collection called 'crud_tour' and deletes it at the end.
"""
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv
from pymongo import ASCENDING, DESCENDING, MongoClient, ReturnDocument

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
uri = os.getenv("MONGODB_URI")
if not uri:
    sys.exit("MONGODB_URI is not set.")

client = MongoClient(uri, serverSelectionTimeoutMS=5000, tz_aware=True)
col = client[os.getenv("MONGODB_DB_NAME", "mailgenai")]["crud_tour"]
col.drop()  # start clean

# ---------- CREATE ----------
start = datetime(2026, 12, 1, tzinfo=timezone.utc)
docs = []
for i, (user, kind, tokens) in enumerate([
    ("u1", "cold_email", 430), ("u1", "follow_up", 300), ("u1", "linkedin_message", 180),
    ("u2", "cold_email", 450), ("u1", "cold_email", 410), ("u2", "networking_message", 380),
    ("u1", "networking_message", 360),
]):
    docs.append({
        "user_id": user,
        "outreach_type": kind,
        "input": {"recipient_name": f"Recipient {i}", "tone": "professional"},
        "output": {"content": f"Message {i}"},
        "llm": {"usage": {"total_tokens": tokens}},
        "is_favorite": False,
        "created_at": start + timedelta(days=i),
    })
result = col.insert_many(docs)
print("1. inserted", len(result.inserted_ids), "documents")

# ---------- READ: filters ----------
print("2. u1 records:", col.count_documents({"user_id": "u1"}))
print("3. u1 cold emails:", col.count_documents({"user_id": "u1", "outreach_type": "cold_email"}))
print("4. emails of either kind:",
      col.count_documents({"outreach_type": {"$in": ["cold_email", "follow_up"]}}))
print("5. >= 400 tokens:", col.count_documents({"llm.usage.total_tokens": {"$gte": 400}}))  # dot notation

# ---------- READ: projection, sorting, pagination ----------
newest_first = (col.find({"user_id": "u1"}, {"_id": 0, "outreach_type": 1, "created_at": 1})
                .sort("created_at", DESCENDING))
print("6. u1 newest first:", [d["outreach_type"] for d in newest_first])

page_size = 2
for page in range(3):
    cursor = (col.find({"user_id": "u1"}, {"_id": 0, "input.recipient_name": 1})
              .sort([("created_at", DESCENDING), ("_id", DESCENDING)])
              .skip(page * page_size).limit(page_size))
    print(f"7. page {page + 1}:", [d["input"]["recipient_name"] for d in cursor])

# ---------- UPDATE ----------
first = col.find_one({"user_id": "u1"}, sort=[("created_at", ASCENDING)])
col.update_one({"_id": first["_id"]}, {"$set": {"is_favorite": True}})
updated = col.find_one_and_update(
    {"_id": first["_id"], "user_id": "u1"},
    {"$set": {"output.content": "Edited message"}, "$inc": {"edit_count": 1}},
    return_document=ReturnDocument.AFTER,
)
print("8. after update:", updated["is_favorite"], updated["output"]["content"], updated["edit_count"])
many = col.update_many({"user_id": "u2"}, {"$set": {"archived": True}})
print("9. update_many matched/modified:", many.matched_count, many.modified_count)

# ---------- DELETE ----------
print("10. delete_one other user's id as u2:",
      col.delete_one({"_id": first["_id"], "user_id": "u2"}).deleted_count)  # 0: wrong owner
print("11. delete_one as owner:", col.delete_one({"_id": first["_id"], "user_id": "u1"}).deleted_count)

# ---------- INDEXES ----------
col.create_index([("user_id", ASCENDING), ("created_at", DESCENDING)], name="user_history")
print("12. indexes:", sorted(col.index_information().keys()))

# ---------- AGGREGATION: token usage per user and mode ----------
pipeline = [
    {"$group": {"_id": {"user": "$user_id", "type": "$outreach_type"},
                "count": {"$sum": 1}, "tokens": {"$sum": "$llm.usage.total_tokens"}}},
    {"$sort": {"tokens": -1}},
    {"$limit": 3},
]
for row in col.aggregate(pipeline):
    print("13.", row["_id"]["user"], row["_id"]["type"], row["count"], "docs", row["tokens"], "tokens")

col.drop()
client.close()
print("14. cleaned up")
