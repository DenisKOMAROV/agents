from agentic_rag.domain.agent import CalculatorInput, GetTimeInput, ReadFileInput


def test_calculator_input_schema_has_no_title_and_forbids_additional() -> None:
    schema = CalculatorInput.tool_input_schema()
    assert "title" not in schema
    assert schema["additionalProperties"] is False


def test_read_file_input_schema_has_no_title_and_forbids_additional() -> None:
    schema = ReadFileInput.tool_input_schema()
    assert "title" not in schema
    assert schema["additionalProperties"] is False


def test_get_time_input_schema_has_no_title_and_forbids_additional() -> None:
    schema = GetTimeInput.tool_input_schema()
    assert "title" not in schema
    assert schema["additionalProperties"] is False
