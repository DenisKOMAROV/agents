from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import ValidationError

from agentic_rag.api.routers.health import get_settings
from agentic_rag.domain.classification import ClassifyRequest, ClassifyResponse
from agentic_rag.domain.settings import Settings
from agentic_rag.service.anthropic_classifier_client import AnthropicClassifierClient
from agentic_rag.service.classifier import ClassifierService

router = APIRouter()


def get_classifier_service(
    settings: Annotated[Settings, Depends(get_settings)],
) -> ClassifierService:
    return ClassifierService(AnthropicClassifierClient(settings), settings)


@router.post("/classify", response_model=ClassifyResponse)
def classify(
    request: ClassifyRequest,
    service: Annotated[ClassifierService, Depends(get_classifier_service)],
) -> ClassifyResponse:
    try:
        return service.classify(request)
    except ValidationError as exc:
        raise HTTPException(
            status_code=502,
            detail="classifier returned malformed structured output",
        ) from exc
