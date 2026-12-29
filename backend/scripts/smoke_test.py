"""End-to-end check against a RUNNING server (real Groq + real MongoDB).

Start the server first, then from the backend/ folder:
    python scripts/smoke_test.py                       (defaults to http://localhost:8000)
    python scripts/smoke_test.py https://your-app.onrender.com
It registers a throw-away user, generates all four types, reads history and deletes one record.
Each run uses about 4 Groq requests.
"""
import sys
import uuid

import httpx

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000").rstrip("/")
email = f"smoke-{uuid.uuid4().hex[:8]}@example.com"
password = "smoke-test-password-123"

common = {
    "recipient_name": "Priya Sharma", "recipient_role": "Engineering Manager",
    "recipient_company": "Razorpay", "sender_name": "Arjun Mehta",
    "sender_background": "Final-year B.Tech CSE student",
    "purpose": "Ask about backend internship openings for summer 2027",
    "relevant_experience": "Built a FastAPI + MongoDB app that calls the Groq API",
    "tone": "professional",
}
payloads = {
    "cold-email": common,
    "follow-up": {**common, "previous_message_summary": "Emailed last week about internships",
                  "days_since_last_contact": 7},
    "linkedin-message": common,
    "networking-message": {**common, "connection_context": "We met at PyCon India"},
}

with httpx.Client(base_url=BASE, timeout=60) as http:
    print("health:", http.get("/health").json())
    http.post("/auth/register", json={"name": "Smoke Test", "email": email, "password": password}).raise_for_status()
    login = http.post("/auth/login", json={"email": email, "password": password})
    login.raise_for_status()
    token = login.json()["access_token"]
    user_id = login.json()["user"]["user_id"]
    headers = {"Authorization": f"Bearer {token}"}

    record_ids = []
    for endpoint, body in payloads.items():
        r = http.post(f"/generate/{endpoint}", json=body, headers=headers)
        print(f"\n=== {endpoint} -> HTTP {r.status_code}")
        r.raise_for_status()
        data = r.json()
        record_ids.append(data["record_id"])
        if data["subject"]:
            print("Subject:", data["subject"])
        print(data["content"])
        print("tokens:", data["usage"]["total_tokens"], "| warnings:", data["warnings"])

    history = http.get(f"/history/{user_id}", headers=headers).json()
    print("\nhistory total:", history["total"])
    print("delete:", http.delete(f"/history/{user_id}/{record_ids[0]}", headers=headers).status_code)
    print("history total after delete:", http.get(f"/history/{user_id}", headers=headers).json()["total"])
