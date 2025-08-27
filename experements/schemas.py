from enum import StrEnum
from typing import Any, Optional

from openai.types.chat import ChatCompletionMessage
from pydantic import BaseModel, RootModel, Field, ConfigDict


class MessageRole(StrEnum):
    """Роли сообщений."""

    DEVELOPER = "developer"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


class Message(BaseModel):
    """Схема сообщения."""

    role: MessageRole = MessageRole.USER
    content: str


class ToolMessage(BaseModel):
    role: MessageRole = MessageRole.TOOL
    tool_call_id: Any
    content: str


class Messages(RootModel[list[Message | ToolMessage | ChatCompletionMessage]]):
    """Схема всего диалога."""


class JsonSchema(BaseModel):
    """Json схема для структурированного ответа gpt."""

    model_config = ConfigDict(populate_by_name=True)
    name: str
    description: Optional[str] = None
    schema_: dict[str, object] = Field(alias="schema")
    strict: Optional[bool] = None

class ResponseFormat(BaseModel):
    """Полный формат для струтурированного ответа."""

    type: str = "json_schema"
    json_schema: dict[str, Any] | JsonSchema
