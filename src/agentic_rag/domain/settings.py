from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

_PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    app_name: str = "agentic_rag"
    version: str = "0.1.0"
    env: str = "dev"

    # Empty default is intentional: domain/repository tests run without a key.
    anthropic_api_key: SecretStr = SecretStr("")
    anthropic_model: str = "claude-sonnet-4-6"
    anthropic_max_tokens: int = 1024
    anthropic_temperature: float = 1.0
    anthropic_thinking_budget_tokens: int = 1024
    system_prompt: str = "You are a helpful assistant."

    agent_max_iterations: int = 8
    agent_file_root: Path = _PROJECT_ROOT / "data"
    agent_human_in_the_loop: bool = False
    agent_langgraph_recursion_limit: int | None = None

    def effective_langgraph_recursion_limit(self) -> int:
        if self.agent_langgraph_recursion_limit is not None:
            return self.agent_langgraph_recursion_limit
        return self.agent_max_iterations * 2
