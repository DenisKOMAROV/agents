from agentic_rag.domain.health import HealthStatus
from agentic_rag.domain.settings import Settings


class HealthService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def check(self) -> HealthStatus:
        return HealthStatus(status="ok", version=self._settings.version)
