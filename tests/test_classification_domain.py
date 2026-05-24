import pytest
from pydantic import ValidationError

from agentic_rag.domain.classification import Classification


def test_classification_validates_confidence_bounds() -> None:
    with pytest.raises(ValidationError):
        Classification(
            category="billing",  # type: ignore[arg-type]  # reason: enum coercion from str is the public usage shape
            priority="low",  # type: ignore[arg-type]  # reason: enum coercion from str is the public usage shape
            summary="x",
            confidence=1.5,
        )
    with pytest.raises(ValidationError):
        Classification(
            category="billing",  # type: ignore[arg-type]  # reason: enum coercion from str is the public usage shape
            priority="low",  # type: ignore[arg-type]  # reason: enum coercion from str is the public usage shape
            summary="x",
            confidence=-0.1,
        )


def test_classification_enums_reject_unknown_values() -> None:
    with pytest.raises(ValidationError):
        Classification(
            category="not-a-category",  # type: ignore[arg-type]  # reason: deliberately invalid enum value to assert validation
            priority="low",  # type: ignore[arg-type]  # reason: enum coercion from str is the public usage shape
            summary="x",
            confidence=0.5,
        )


def test_tool_input_schema_has_required_fields_and_no_additional_properties() -> None:
    schema = Classification.tool_input_schema()

    assert schema["additionalProperties"] is False
    assert "title" not in schema
    assert set(schema["required"]) == {"category", "priority", "summary", "confidence"}
