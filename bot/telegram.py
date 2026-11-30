"""Запросы к Telegram Bot API через requests (как в echo-боте из лекции 4).

Если нет интернета, requests бросает requests.RequestException.
Если Telegram ответил ошибкой, бросаем requests.HTTPError с его объяснением.
И то и другое ловим в main.py.
"""

from pathlib import Path

import requests

API_URL = "https://api.telegram.org/bot"


def check(response: requests.Response) -> None:
    """Если Telegram ответил ошибкой, бросаем исключение с его объяснением."""
    if response.status_code != 200:
        raise requests.HTTPError(f"код {response.status_code}, {response.text}")


def get_updates(token: str, offset: int) -> list[dict]:
    """Новые сообщения. Telegram держит запрос до 30 секунд, пока ждёт их."""
    response = requests.get(
        f"{API_URL}{token}/getUpdates",
        params={"offset": offset, "timeout": 30},
        timeout=35,
    )
    check(response)
    return response.json()["result"]


def send_message(token: str, chat_id: int, text: str, buttons: list[list[str]] | None = None) -> None:
    """Отправляет текст. buttons это ряды кнопок под полем ввода."""
    data = {"chat_id": chat_id, "text": text}
    if buttons is not None:
        keyboard = []
        for row in buttons:
            keyboard.append([{"text": button} for button in row])
        data["reply_markup"] = {"keyboard": keyboard, "resize_keyboard": True}
    response = requests.post(f"{API_URL}{token}/sendMessage", json=data, timeout=20)
    check(response)


def send_photo(token: str, chat_id: int, path: Path, caption: str) -> None:
    """Отправляет картинку из файла с подписью."""
    with open(path, "rb") as photo:
        response = requests.post(
            f"{API_URL}{token}/sendPhoto",
            data={"chat_id": chat_id, "caption": caption},
            files={"photo": photo},
            timeout=30,
        )
    check(response)
