# MailGenAI – AI Outreach Automation Platform

[![Launch MailGenAI](https://img.shields.io/badge/Launch-MailGenAI-2563eb?style=for-the-badge)](https://bookish-waffle-9747w94v4qgc9775-8000.app.github.dev/)

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/STubBOrnn/MailGenAI?quickstart=1)

MailGenAI generates personalised outreach messages with the **Groq LLM API** and stores every request and result in **MongoDB**, so each user can come back to their own history.

It supports four generation modes:

| Mode | Endpoint | Output |
|------|----------|--------|
| Cold email | `POST /generate/cold-email` | Subject + 90–150 word email |
| Follow-up email | `POST /generate/follow-up` | Subject + 50–110 word email |
| LinkedIn connection note | `POST /generate/linkedin-message` | Note of at most 200 characters |
| Networking / introduction message | `POST /generate/networking-message` | 70–130 word message |

## Features

- Engineered prompt templates (system rules + per-mode task + delimited user data) that forbid invented facts and resist prompt injection.
- REST API built with FastAPI, with automatic validation (Pydantic) and interactive docs at `/docs`.
- Structured MongoDB records: inputs, outputs, prompt version, model, token usage and timestamps.
- Per-user history with pagination, filtering, favourites, edits and deletion.
- Account registration and login (Argon2 password hashing, JWT bearer tokens); users can only read their own history.
- Duplicate-click protection (`client_request_id` + unique index) and per-user rate limiting.
- Clean error handling for Groq failures (rate limits, timeouts, outages) and database outages.
- Plain HTML/CSS/JavaScript frontend served by the same backend.
- 50 automated tests (pytest + mongomock + a fake LLM), no API key needed to run them.

## Tech stack

Python 3.11+ · FastAPI · Uvicorn · Groq Python SDK · PyMongo · MongoDB Atlas · Pydantic · PyJWT · pwdlib (Argon2) · HTML/CSS/JavaScript · pytest

## Architecture

```
Browser (index.html + script.js)
   │  fetch() JSON over HTTPS, Authorization: Bearer <JWT>
   ▼
FastAPI (backend/app/main.py)
   ├─ routes/      auth.py · generate.py · history.py
   ├─ core/        config · security (hash, JWT) · dependencies · rate limit
   ├─ prompts/     templates.py (4 modes) · output_parser.py
   ├─ services/    generation_service · llm_service (Groq) · history_service · user_service
   └─ database/    mongodb.py (client, indexes)
        │                         │
        ▼                         ▼
   Groq API                 MongoDB Atlas
 (chat completions)    users · generations collections
```

## Project structure

```
MailGenAI/
├── backend/
│   ├── app/            # application package (see Architecture)
│   ├── scripts/        # check_groq.py, check_mongo.py, smoke_test.py, hello_api.py
│   ├── tests/          # pytest suite
│   └── pytest.ini
├── frontend/           # index.html, style.css, script.js
├── docs/               # Postman collection, screenshots
├── .env.example        # copy to .env and fill in
├── .gitignore
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

## Getting started

### 1. Prerequisites
- Python 3.11 or newer
- A free Groq API key: https://console.groq.com/keys
- A free MongoDB Atlas cluster and its connection string

### 2. Install

```bash
git clone https://github.com/<your-username>/MailGenAI.git
cd MailGenAI
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
```

### 3. Configure

```bash
cp .env.example .env        # Windows: copy .env.example .env
```

Fill in `GROQ_API_KEY`, `MONGODB_URI` and `JWT_SECRET_KEY` (generate one with
`python -c "import secrets; print(secrets.token_hex(32))"`).

### 4. Check your keys

```bash
cd backend
python scripts/check_groq.py
python scripts/check_mongo.py
```

### 5. Run

```bash
cd backend
uvicorn app.main:app --reload
```

- App: http://localhost:8000
- Swagger UI: http://localhost:8000/docs

### 6. Test

```bash
cd backend
pytest -v                           # 50 offline tests
python scripts/smoke_test.py        # live end-to-end check (server must be running; uses ~4 Groq requests)
```

## Environment variables

| Name | Required | Default | Purpose |
|------|----------|---------|---------|
| `GROQ_API_KEY` | yes | – | Groq API key |
| `GROQ_MODEL` | no | `llama-3.3-70b-versatile` | Groq model ID |
| `GROQ_TEMPERATURE` | no | `0.7` | Creativity (0–2) |
| `GROQ_MAX_COMPLETION_TOKENS` | no | `600` | Max tokens generated per request |
| `GROQ_TIMEOUT_SECONDS` | no | `30` | Groq request timeout |
| `MONGODB_URI` | yes | – | MongoDB connection string |
| `MONGODB_DB_NAME` | no | `mailgenai` | Database name |
| `JWT_SECRET_KEY` | yes | – | Secret used to sign login tokens |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | no | `60` | Token lifetime |
| `ALLOWED_ORIGINS` | no | `http://localhost:8000,...` | CORS allow-list |
| `GENERATION_RATE_LIMIT_PER_MINUTE` | no | `10` | Generations per user per minute |

## API reference

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| POST | `/auth/register` | – | Create an account → 201 |
| POST | `/auth/login` | – | Get a JWT access token |
| GET | `/auth/me` | Bearer | Current user |
| POST | `/generate/cold-email` | Bearer | Generate + save a cold email → 201 |
| POST | `/generate/follow-up` | Bearer | Generate + save a follow-up → 201 |
| POST | `/generate/linkedin-message` | Bearer | Generate + save a LinkedIn note → 201 |
| POST | `/generate/networking-message` | Bearer | Generate + save a networking message → 201 |
| GET | `/history/{user_id}` | Bearer (owner) | Paginated history (`limit`, `skip`, `outreach_type`, `favorites_only`) |
| GET | `/history/{user_id}/{record_id}` | Bearer (owner) | One record with all inputs |
| PATCH | `/history/{user_id}/{record_id}` | Bearer (owner) | Update `is_favorite` / `edited_content` |
| DELETE | `/history/{user_id}/{record_id}` | Bearer (owner) | Delete a record → 204 |
| GET | `/health` | – | Service and database status |

Full, interactive documentation is generated automatically at `/docs`.

## Security notes

- Secrets are read from environment variables; `.env` is git-ignored.
- Passwords are hashed with Argon2; only the hash is stored.
- The user id used for history comes from a signed JWT, and every query filters by it.
- User text is placed inside delimited tags and cleaned before it reaches the model.
- Known limitations: in-memory rate limiter (per process), tokens stored in `sessionStorage`, no email verification or password reset. See the guide for the production upgrade path.

## Screenshots

| Login | Generated cold email |
|-------|----------------------|
| ![Login](docs/screenshots/ui_login.png) | ![Generated cold email](docs/screenshots/ui_generated.png) |

| History | LinkedIn note with character count |
|---------|-----------------------------------|
| ![History](docs/screenshots/ui_history.png) | ![LinkedIn note](docs/screenshots/ui_linkedin.png) |

The screenshots show sample text. Replace them with captures from your own deployment.

## License

MIT
