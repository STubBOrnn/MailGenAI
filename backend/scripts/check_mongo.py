"""Step 2 of the project: prove you can connect to MongoDB Atlas and do CRUD.

Run from the backend/ folder:   python scripts/check_mongo.py
It creates, reads, updates and deletes one throw-away document.
"""
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import PyMongoError

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

uri = os.getenv("MONGODB_URI")
db_name = os.getenv("MONGODB_DB_NAME", "mailgenai")
if not uri:
    sys.exit("MONGODB_URI is not set. Copy .env.example to .env and paste your connection string.")

client = MongoClient(uri, serverSelectionTimeoutMS=5000, tz_aware=True)
try:
    client.admin.command("ping")
    print("1. Ping OK - connected to MongoDB")

    collection = client[db_name]["connection_check"]

    result = collection.insert_one({"message": "hello", "created_at": datetime.now(timezone.utc)})
    print("2. Inserted document with _id:", result.inserted_id)

    found = collection.find_one({"_id": result.inserted_id})
    print("3. Found:", found)

    collection.update_one({"_id": result.inserted_id}, {"$set": {"message": "hello again"}})
    print("4. After update:", collection.find_one({"_id": result.inserted_id})["message"])

    collection.delete_one({"_id": result.inserted_id})
    print("5. Deleted. Documents left with that _id:",
          collection.count_documents({"_id": result.inserted_id}))
except PyMongoError as error:
    sys.exit(f"MongoDB error: {error}")
finally:
    client.close()
