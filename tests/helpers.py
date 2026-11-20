"""Поддельный Telegram и заготовки обновлений для тестов.

Настоящий Telegram здесь не нужен: FakeTelegram просто записывает,
что бот хотел отправить, чтобы это можно было проверить.
"""

from typing import Any


class FakeTelegram:
    """Вместо настоящего Telegram: запоминаем, что бот хотел отправить."""

    def __init__(self) -> None:
        self.messages: list[str] = []
        self.keyboards: list[Any] = []
        self.photos: list[str] = []
        self.answered: list[str] = []

    def send_message(self, chat_id: int, text: str, keyboard: Any = None) -> None:
        self.messages.append(text)
        self.keyboards.append(keyboard)

    def send_photo(self, chat_id: int, path: str) -> None:
        self.photos.append(path)

    def answer_callback(self, callback_id: str) -> None:
        self.answered.append(callback_id)


def message_update(user_id: int, text: str) -> dict[str, Any]:
    """Обновление «человек написал текст»."""
    return {
        "update_id": 1,
        "message": {"chat": {"id": user_id}, "from": {"id": user_id}, "text": text},
    }


def callback_update(user_id: int, data: str) -> dict[str, Any]:
    """Обновление «человек нажал кнопку» с её callback_data."""
    return {
        "update_id": 2,
        "callback_query": {
            "id": "callback-1",
            "from": {"id": user_id},
            "data": data,
            "message": {"chat": {"id": user_id}},
        },
    }


def last_message(api: FakeTelegram) -> str:
    """Последнее, что бот отправил в чат."""
    return api.messages[-1]
