"""The four generation endpoints. Each one is a thin wrapper around generate_outreach()."""
from fastapi import APIRouter, Depends, Response, status
from pymongo.database import Database

from app.core.dependencies import CurrentUser, enforce_generation_rate_limit, get_llm_service
from app.database.mongodb import get_db
from app.schemas.outreach import (
    ColdEmailRequest,
    FollowUpRequest,
    GenerationResponse,
    LinkedInMessageRequest,
    NetworkingMessageRequest,
    OutreachType,
)
from app.services.generation_service import generate_outreach
from app.services.llm_service import LLMService

router = APIRouter(prefix="/generate", tags=["Generate outreach"])


def _set_status(response: Response, result: GenerationResponse) -> GenerationResponse:
    # 201 Created when a new record was saved; 200 OK for a duplicate or an unsaved result.
    response.status_code = status.HTTP_201_CREATED if result.saved and not result.duplicate else status.HTTP_200_OK
    return result


@router.post("/cold-email", response_model=GenerationResponse, status_code=status.HTTP_201_CREATED)
def cold_email(
    body: ColdEmailRequest,
    response: Response,
    user: CurrentUser = Depends(enforce_generation_rate_limit),
    db: Database = Depends(get_db),
    llm: LLMService = Depends(get_llm_service),
) -> GenerationResponse:
    result = generate_outreach(OutreachType.COLD_EMAIL, body, user.user_id, db, llm)
    return _set_status(response, result)


@router.post("/follow-up", response_model=GenerationResponse, status_code=status.HTTP_201_CREATED)
def follow_up(
    body: FollowUpRequest,
    response: Response,
    user: CurrentUser = Depends(enforce_generation_rate_limit),
    db: Database = Depends(get_db),
    llm: LLMService = Depends(get_llm_service),
) -> GenerationResponse:
    result = generate_outreach(OutreachType.FOLLOW_UP, body, user.user_id, db, llm)
    return _set_status(response, result)


@router.post("/linkedin-message", response_model=GenerationResponse, status_code=status.HTTP_201_CREATED)
def linkedin_message(
    body: LinkedInMessageRequest,
    response: Response,
    user: CurrentUser = Depends(enforce_generation_rate_limit),
    db: Database = Depends(get_db),
    llm: LLMService = Depends(get_llm_service),
) -> GenerationResponse:
    result = generate_outreach(OutreachType.LINKEDIN_MESSAGE, body, user.user_id, db, llm)
    return _set_status(response, result)


@router.post("/networking-message", response_model=GenerationResponse, status_code=status.HTTP_201_CREATED)
def networking_message(
    body: NetworkingMessageRequest,
    response: Response,
    user: CurrentUser = Depends(enforce_generation_rate_limit),
    db: Database = Depends(get_db),
    llm: LLMService = Depends(get_llm_service),
) -> GenerationResponse:
    result = generate_outreach(OutreachType.NETWORKING_MESSAGE, body, user.user_id, db, llm)
    return _set_status(response, result)
