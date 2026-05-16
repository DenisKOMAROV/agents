from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends

from agentic_rag.domain.health import HealthStatus
from agentic_rag.domain.settings import Settings
from agentic_rag.service.health import HealthService

router = APIRouter()


@lru_cache
def get_settings() -> Settings:
    # Cached so the .env file is read once per process, not on every request.
    return Settings()


def get_health_service(
    settings: Annotated[Settings, Depends(get_settings)],
) -> HealthService:
    return HealthService(settings)


@router.get("/health", response_model=HealthStatus)
def health(
    service: Annotated[HealthService, Depends(get_health_service)],
) -> HealthStatus:
    return service.check()
