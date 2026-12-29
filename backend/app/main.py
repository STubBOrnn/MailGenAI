"""MailGenAI application entry point.

Run from the backend/ folder:
    uvicorn app.main:app --reload
Then open http://localhost:8000 (app) or http://localhost:8000/docs (Swagger UI).
"""
import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.core.config import PROJECT_ROOT, settings
from app.database import mongodb
from app.routes import auth, generate, history
from app.services.llm_service import LLMServiceError

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("mailgenai")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Code before `yield` runs once at startup; code after it runs at shutdown."""
    missing = settings.missing_required()
    if missing:
        raise RuntimeError(f"Missing environment variables: {', '.join(missing)}. See .env.example.")
    db = mongodb.connect(settings.mongodb_uri, settings.mongodb_db_name)
    if mongodb.ping(db):
        mongodb.create_indexes(db)
        logger.info("Connected to MongoDB database '%s'", settings.mongodb_db_name)
    else:
        logger.error("MongoDB is not reachable. The API will start, but database calls will return 503.")
    yield
    mongodb.close()


app = FastAPI(
    title="MailGenAI API",
    description="Generate personalised outreach with the Groq LLM API and keep per-user history in MongoDB.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS: which OTHER websites may call this API from a browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=False,  # we send the token in a header, not in cookies
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Give each request an id and log method, path, status and duration (never bodies)."""
    request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    request.state.request_id = request_id
    started = time.perf_counter()
    response = await call_next(request)
    duration_ms = int((time.perf_counter() - started) * 1000)
    response.headers["X-Request-ID"] = request_id
    logger.info("%s %s -> %s (%d ms) id=%s", request.method, request.url.path,
                response.status_code, duration_ms, request_id)
    return response


@app.exception_handler(LLMServiceError)
async def handle_llm_error(request: Request, exc: LLMServiceError):
    headers = {"Retry-After": str(exc.retry_after)} if exc.retry_after else None
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message}, headers=headers)


@app.exception_handler(PyMongoError)
async def handle_db_error(request: Request, exc: PyMongoError):
    logger.error("Database error on %s: %s", request.url.path, exc)
    return JSONResponse(status_code=503, content={"detail": "The database is unavailable. Please try again."})


app.include_router(auth.router)
app.include_router(generate.router)
app.include_router(history.router)


@app.get("/health", tags=["System"])
def health(db: Database = Depends(mongodb.get_db)) -> dict:
    return {"status": "ok", "database": "ok" if mongodb.ping(db) else "unavailable"}


# Serve the frontend (index.html, style.css, script.js) from the same server.
# Mounted LAST so it never hides the API routes above.
FRONTEND_DIR = PROJECT_ROOT / "frontend"
if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
