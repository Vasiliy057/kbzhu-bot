"""Общение с Telegram через requests.

Всё общение идёт одним путём: _send() собирает адрес, отправляет запрос
и отвечает за две вещи — сеть может отказать, Telegram может ответить ошибкой.
Поэтому и sendMessage, и sendPhoto разбирают ответ одинаково, в одном месте.
"""

from typing import Any

import requests

from bot.keyboards import Keyboard

BASE_URL = "https://api.telegram.org/bot"


class TelegramError(Exception):
    """Сбой сети или отказ Telegram. Ловится в main.py."""


class Telegram:
    def __init__(self, token: str) -> None:
        self.token = token

    # ---- один путь на все запросы ----

    def _send(
        self,
        method: str,
        payload: dict[str, Any] | None = None,
        data: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
        timeout: int = 40,
    ) -> Any:
        """Вызвать метод Telegram API и вернуть поле result.

        payload уходит как JSON, data и files — как форма с файлом.
        Сбой сети и отказ Telegram превращаются в TelegramError.
        """
        url = f"{BASE_URL}{self.token}/{method}"

        try:
            response = requests.post(
                url,
                json=payload,
                data=data,
                files=files,
                timeout=timeout,
            )
        except requests.RequestException as error:
            raise TelegramError(f"сеть: {error}") from error

        try:
            answer = response.json()
        except ValueError as error:
            raise TelegramError(f"ответ не JSON: {response.text[:200]}") from error

        if not answer.get("ok"):
            raise TelegramError(f"telegram: {answer.get('description', '?')}")

        return answer.get("result")

    # ---- получение сообщений ----

    def get_updates(self, offset: int, timeout: int = 25) -> list[dict[str, Any]]:
        """Long polling: висим до 25 секунд, ждём новые сообщения."""
        result = self._send(
            "getUpdates",
            {"offset": offset, "timeout": timeout},
            timeout=timeout + 15,
        )
        return result or []

    # ---- ответы ----

    def send_message(
        self,
        chat_id: int,
        text: str,
        keyboard: Keyboard | None = None,
    ) -> dict[str, Any] | None:
        """Отправить текст, при необходимости с inline-кнопками."""
        payload: dict[str, Any] = {"chat_id": chat_id, "text": text}
        if keyboard is not None:
            payload["reply_markup"] = {"inline_keyboard": keyboard}
        return self._send("sendMessage", payload)

    def send_photo(self, chat_id: int, path: str) -> dict[str, Any] | None:
        """Отправить картинку: файл загружается формой, без JSON."""
        with open(path, "rb") as photo:
            return self._send(
                "sendPhoto",
                data={"chat_id": chat_id},
                files={"photo": photo},
                timeout=60,
            )

    def answer_callback(self, callback_id: str) -> bool | None:
        """Погасить «часики» на нажатой кнопке."""
        return self._send("answerCallbackQuery", {"callback_query_id": callback_id})
