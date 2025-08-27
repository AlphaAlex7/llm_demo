from typing import Any

import httpx
from openai import OpenAI
from openai.types.chat import ChatCompletion, ChatCompletionMessage
from pydantic import BaseModel

from schemas import Messages, ResponseFormat, JsonSchema, MessageRole, ToolMessage, Message


class CustomOpenAI(OpenAI):
    """Кастомный клиент для автоподставления прокси, и обертки над апи.

    Все методы стандартного клиента сохранены.
    """

    def __init__(self, llm_api_key: str, proxy_url: str | None = None, gpt_model: str = "gpt-4o", *args: Any,
                 **kwargs: Any) -> None:
        """Конструктор.

        Подставляем прокси ключ, и указываем модель дефолтную.

        Raises
        ------
        ValueError
            Если нет прокси в базе.
        """
        self.gpt_model = gpt_model
        http_client = httpx.Client(proxy=proxy_url)
        super().__init__(
            *args,
            http_client=http_client,
            api_key=llm_api_key,
            **kwargs,
        )

    def chat_and_print(self, message: Messages, **kwargs: Any) -> None:
        """Для теста.

        Parameters
        ----------
        message : Messages
            Контекст диалога.
        kwargs : Any
            прочие параметры.
        """
        resp = self.request_chat(message, **kwargs)
        print(resp.choices[0].message.content)

    def request_chat(self, message: Messages, **kwargs: Any) -> ChatCompletion:
        """Упрощаем основной запрос к чату.

        Parameters
        ----------
        message : Messages
            Контекст диалога.
        kwargs : Any
            прочие параметры.

        Returns
        -------
        ChatCompletion
            Ответ от gpt.
        """
        return self.chat.completions.create(  # type: ignore[no-any-return]
            model=kwargs.pop("model", str(self.gpt_model)),
            messages=message.model_dump(),
            **kwargs,
        )

    def request_with_format(
            self,
            message: Messages,
            response_format: type[BaseModel],
            **kwargs: Any,
    ) -> ChatCompletion:
        """Запрос к GPT cо структурированным ответом.

        Parameters
        ----------
        message : Messages
            контекст беседы.
        response_format : type[BaseModel]
            Модель Pydantic в формате которого ожидается ответ.
        kwargs : Any
            доп атрибуты.

        Returns
        -------
        ChatCompletion
            Полный ответ api.
        """
        return self.request_chat(
            message=message,
            response_format=ResponseFormat(
                json_schema=JsonSchema(
                    schema=response_format.model_json_schema(),
                    name=response_format.__name__,
                )
            ).model_dump(by_alias=True),
            **kwargs,
        )


class ContextManager:
    """Вспомогательный класс для управления диалогом."""

    def __init__(self) -> None:
        """Конструктор."""
        self._context = Messages([])
        self._dev_msg: Message | None = None

    def add_user_message(self, msg: str) -> None:
        """Добавить сообщение пользователя.

        Parameters
        ----------
        msg : str
            Текст сообщения.
        """
        self._context.root.append(Message(role=MessageRole.USER, content=msg))

    def add_system_message(self, msg: str) -> None:
        """Добавить системную инструкцию.

        Parameters
        ----------
        msg : str
            Текст сообщения.
        """
        self._dev_msg = Message(role=MessageRole.DEVELOPER, content=msg)

    def add_dev_instruction(self, msg: str) -> None:
        self._context.root.append(
            Message(role=MessageRole.DEVELOPER, content=msg)
        )

    def add_assistant_message(self, msg: str | ChatCompletionMessage) -> None:
        """Добавить сообщение ассистента.

        Parameters
        ----------
        msg : str
            Текст сообщения.
        """
        if isinstance(msg, ChatCompletionMessage):
            self._context.root.append(msg)
            return
        self._context.root.append(
            Message(role=MessageRole.ASSISTANT, content=msg)
        )

    def add_tool_call(self, content: str, tool_call_id: Any) -> None:
        self._context.root.append(
            ToolMessage(role=MessageRole.TOOL, content=content, tool_call_id=tool_call_id)
        )

    @property
    def context(self) -> Messages:
        """Свойство для получения контекста.

        Returns
        -------
        Messages
            Контекст диалога.
        """
        if self._dev_msg:
            return Messages([self._dev_msg, *self._context.root])
        return self._context

    def clear(self) -> None:
        """Очистить весь диалог."""
        self._context = Messages([])
        self._dev_msg = None

    def clear_msg(self) -> None:
        """Очистить только сообщения не трогая системный промпт.."""
        self._context = Messages([])
