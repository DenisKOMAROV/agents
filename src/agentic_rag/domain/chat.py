from typing import Literal

from pydantic import BaseModel

Role = Literal["user", "assistant"]


class ChatMessage(BaseModel):
    role: Role
    content: str


class ChatTurnRequest(BaseModel):
    conversation_id: str | None = None
    message: str
