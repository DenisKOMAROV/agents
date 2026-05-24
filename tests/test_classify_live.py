import pytest
from fastapi.testclient import TestClient

from agentic_rag.domain.classification import (
    Classification,
    ClassifyRequest,
    ClassifyResponse,
    TicketCategory,
)
from agentic_rag.domain.settings import Settings
from agentic_rag.service.anthropic_classifier_client import AnthropicClassifierClient
from agentic_rag.service.classifier import ClassifierService

_has_key = bool(Settings().anthropic_api_key.get_secret_value())

pytestmark = pytest.mark.skipif(
    not _has_key, reason="ANTHROPIC_API_KEY not set; live Anthropic call skipped"
)

_BILLING_TICKET = "My credit card was charged twice this month."


def test_classifier_service_returns_typed_object() -> None:
    settings = Settings(anthropic_max_tokens=512)
    service = ClassifierService(AnthropicClassifierClient(settings), settings)

    result = service.classify(ClassifyRequest(text=_BILLING_TICKET))

    assert isinstance(result.classification, Classification)
    assert result.classification.category == TicketCategory.billing
    assert 0.0 <= result.classification.confidence <= 1.0
    assert len(result.classification.summary) >= 1
    assert result.usage.input_tokens > 0
    assert result.usage.output_tokens > 0
    assert result.thinking is None


def test_classifier_endpoint_round_trip(client: TestClient) -> None:
    response = client.post(
        "/classify",
        json={"text": _BILLING_TICKET, "thinking": {"enabled": False}},
    )

    assert response.status_code == 200
    body = ClassifyResponse.model_validate(response.json())
    assert body.classification.category == TicketCategory.billing
    assert body.usage.input_tokens > 0
    assert body.thinking is None


def test_classifier_with_thinking_enabled(client: TestClient) -> None:
    response = client.post(
        "/classify",
        json={
            "text": _BILLING_TICKET,
            "thinking": {"enabled": True, "budget_tokens": 1024},
        },
    )

    assert response.status_code == 200
    body = ClassifyResponse.model_validate(response.json())
    assert body.thinking is not None
    assert len(body.thinking) > 0
    assert body.usage.output_tokens > 50
