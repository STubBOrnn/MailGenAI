"""The heart of MailGenAI: prompt -> Groq -> parse -> save -> respond."""
import logging
from datetime import datetime, timezone
from typing import Any

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.database.mongodb import GENERATIONS
from app.prompts.output_parser import parse_output, quality_warnings
from app.prompts.templates import TEMPLATES
from app.schemas.outreach import GenerationResponse, OutreachRequestBase, OutreachType, TokenUsage
from app.services.llm_service import LLMResult, LLMService

logger = logging.getLogger("mailgenai.generation")


def generate_outreach(
    outreach_type: OutreachType,
    request: OutreachRequestBase,
    user_id: str,
    db: Database,
    llm: LLMService,
) -> GenerationResponse:
    # 1. Was this exact click already processed? (double-click / network retry)
    if request.client_request_id:
        existing = _find_by_client_request_id(db, user_id, request.client_request_id)
        if existing is not None:
            return response_from_document(existing, duplicate=True)

    # 2. Build the prompt for this mode.
    template = TEMPLATES[outreach_type]
    user_prompt = template.build_user_prompt(request)

    # 3. Call Groq. LLMServiceError propagates up and becomes an HTTP error.
    result: LLMResult = llm.generate(template.system_prompt, user_prompt, end_user_id=user_id)

    # 4. Clean up and check the output.
    subject, body = parse_output(result.content, template.has_subject)
    warnings = quality_warnings(subject, body, template.has_subject, template.max_chars, result.finish_reason)

    # 5. Build the MongoDB document (inputs + outputs + metadata).
    now = datetime.now(timezone.utc)
    document: dict[str, Any] = {
        "user_id": user_id,
        "outreach_type": outreach_type.value,
        "input": request.model_dump(mode="json", exclude={"client_request_id"}),
        "prompt": {"template": outreach_type.value, "version": template.version},
        "output": {"subject": subject, "content": body, "warnings": warnings},
        "llm": {
            "provider": "groq",
            "model": result.model,
            "temperature": llm.temperature,
            "finish_reason": result.finish_reason,
            "latency_ms": result.latency_ms,
            "usage": {
                "prompt_tokens": result.prompt_tokens,
                "completion_tokens": result.completion_tokens,
                "total_tokens": result.total_tokens,
            },
        },
        "client_request_id": request.client_request_id,
        "is_favorite": False,
        "edited_content": None,
        "created_at": now,
        "updated_at": now,
    }

    # 6. Save. If MongoDB fails we still return the text: the user already waited for it.
    try:
        inserted = db[GENERATIONS].insert_one(document)
        document["_id"] = inserted.inserted_id
        return response_from_document(document)
    except DuplicateKeyError:
        # Two identical requests raced each other; return the one that won.
        existing = _find_by_client_request_id(db, user_id, request.client_request_id)
        if existing is not None:
            return response_from_document(existing, duplicate=True)
        raise
    except PyMongoError as exc:
        logger.error("Could not save generation for user %s: %s", user_id, exc)
        warnings.append("Generated successfully, but it could not be saved to your history.")
        return response_from_document(document, saved=False)


def _find_by_client_request_id(db: Database, user_id: str, client_request_id: str | None):
    return db[GENERATIONS].find_one({"user_id": user_id, "client_request_id": client_request_id})


def response_from_document(doc: dict[str, Any], duplicate: bool = False, saved: bool = True) -> GenerationResponse:
    return GenerationResponse(
        record_id=str(doc["_id"]) if saved and doc.get("_id") is not None else None,
        saved=saved,
        duplicate=duplicate,
        outreach_type=doc["outreach_type"],
        subject=doc["output"]["subject"],
        content=doc["output"]["content"],
        model=doc["llm"]["model"],
        prompt_version=doc["prompt"]["version"],
        usage=TokenUsage(**doc["llm"]["usage"]),
        warnings=doc["output"]["warnings"],
        created_at=doc["created_at"],
    )
