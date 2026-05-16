from agentic_rag.domain.health import HealthStatus
from agentic_rag.domain.settings import Settings
from agentic_rag.service.health import HealthService


def test_check_reports_ok_with_configured_version() -> None:
    service = HealthService(Settings(version="9.9.9"))

    result = service.check()

    assert result == HealthStatus(status="ok", version="9.9.9")
