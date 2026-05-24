from agentic_rag.domain.classification import (
    Classification,
    ClassifyRequest,
    ClassifyResponse,
)
from agentic_rag.domain.settings import Settings
from agentic_rag.service.anthropic_classifier_client import AnthropicClassifierClient

SYSTEM_PROMPT = (
    "You are a support-ticket triage classifier. You MUST call the "
    "`record_classification` tool exactly once with the structured classification "
    "for the user's ticket. Do not reply with prose, explanations, or any text "
    "outside the tool call."
)

_TOOL_NAME = "record_classification"
_TOOL_DESCRIPTION = "Record the structured classification of a support ticket."


class ClassifierService:
    def __init__(self, client: AnthropicClassifierClient, settings: Settings) -> None:
        self._client = client
        self._default_budget_tokens = settings.anthropic_thinking_budget_tokens

    def classify(self, request: ClassifyRequest) -> ClassifyResponse:
        budget_tokens = request.thinking.budget_tokens or self._default_budget_tokens
        raw = self._client.classify(
            system=SYSTEM_PROMPT,
            user_text=request.text,
            tool_name=_TOOL_NAME,
            tool_description=_TOOL_DESCRIPTION,
            tool_input_schema=Classification.tool_input_schema(),
            thinking_enabled=request.thinking.enabled,
            thinking_budget_tokens=budget_tokens,
        )
        classification = Classification.model_validate(raw.tool_input)
        return ClassifyResponse(
            classification=classification,
            thinking=raw.thinking_text,
            usage=raw.usage,
        )
