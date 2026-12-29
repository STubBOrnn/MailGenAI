"""Shared test setup.

* mongomock gives us an in-memory fake MongoDB (no real server needed).
* FakeLLMService returns canned text instead of calling Groq (no API key,
  no cost, no network, same answer every time).
"""
import os

# Settings are read when app.core.config is imported, so set them first.
os.environ.update({
    "GROQ_API_KEY": "test-key-not-real",
    "MONGODB_URI": "mongodb://localhost:27017",
    "JWT_SECRET_KEY": "test-secret-key-that-is-long-enough-for-hs256",
    "GENERATION_RATE_LIMIT_PER_MINUTE": "5",
})

import mongomock  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.dependencies import generation_limiter, get_llm_service  # noqa: E402
from app.database.mongodb import create_indexes, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.llm_service import LLMResult, LLMServiceError  # noqa: E402

CANNED = {
    "COLD EMAIL": "Subject: Backend internship at Razorpay\n\nHi Priya,\n\nI am Arjun...\n\nBest,\nArjun",
    "FOLLOW-UP": "Subject: Following up: internship question\n\nHi Priya,\n\nA quick follow-up...\n\nArjun",
    "LINKEDIN": "Hi Priya, I'm a final-year CSE student building FastAPI apps and would value connecting.",
    "NETWORKING": "Hi Priya,\n\nIt was great meeting you at PyCon India...\n\nThanks,\nArjun",
}


class FakeLLMService:
    """Behaves like LLMService.generate() but never touches the network."""

    def __init__(self):
        self.temperature = 0.7
        self.calls: list[dict] = []
        self.error: LLMServiceError | None = None  # set this to simulate a Groq failure

    def generate(self, system_prompt: str, user_prompt: str, end_user_id: str | None = None) -> LLMResult:
        self.calls.append({"system": system_prompt, "user": user_prompt, "user_id": end_user_id})
        if self.error is not None:
            raise self.error
        text = next(value for key, value in CANNED.items() if key in user_prompt)
        return LLMResult(text, "llama-3.3-70b-versatile", "stop", 310, 120, 430, 850)


@pytest.fixture
def db():
    database = mongomock.MongoClient(tz_aware=True)["mailgenai_test"]
    create_indexes(database)
    return database


@pytest.fixture
def fake_llm():
    return FakeLLMService()


@pytest.fixture
def client(db, fake_llm):
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_llm_service] = lambda: fake_llm
    generation_limiter.reset()
    # No "with" block: the lifespan (real MongoDB connection) is not started in tests.
    yield TestClient(app)
    app.dependency_overrides.clear()


def register_and_login(client: TestClient, email: str = "arjun@example.com", name: str = "Arjun Mehta") -> dict:
    """Create an account and return {'user_id': ..., 'headers': {...}}."""
    password = "a-long-password-123"
    reg = client.post("/auth/register", json={"name": name, "email": email, "password": password})
    assert reg.status_code == 201, reg.text
    login = client.post("/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    return {"user_id": reg.json()["user_id"], "headers": {"Authorization": f"Bearer {token}"}}


@pytest.fixture
def user(client):
    return register_and_login(client)


@pytest.fixture
def other_user(client):
    return register_and_login(client, email="meera@example.com", name="Meera Iyer")


BASE_INPUT = {
    "recipient_name": "Priya Sharma",
    "recipient_role": "Engineering Manager",
    "recipient_company": "Razorpay",
    "sender_name": "Arjun Mehta",
    "sender_background": "Final-year B.Tech CSE student at VIT Vellore",
    "purpose": "Ask about backend internship openings for summer 2027",
    "relevant_experience": "Built a FastAPI + MongoDB app with Groq integration",
    "tone": "professional",
}

PAYLOADS = {
    "cold-email": dict(BASE_INPUT),
    "follow-up": {**BASE_INPUT, "previous_message_summary": "Emailed on 2 Dec about internships",
                  "days_since_last_contact": 7},
    "linkedin-message": dict(BASE_INPUT),
    "networking-message": {**BASE_INPUT, "connection_context": "We met at PyCon India 2026"},
}
