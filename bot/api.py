"""Общение с Telegram через requests.

Всё общение идёт одним методом call(): он собирает адрес, отправляет запрос
и отвечает за две вещи — сеть может отказать, Telegram может ответить ошибкой.
"""

import requests

BASE_URL = "https://api.telegram.org/bot"


class TelegramError(Exception):
    """Сбой сети или отказ Telegram. Ловится в main.py."""


class Telegram:
    def __init__(self, token):
        self.token = token

    def call(self, method, payload, timeout=40):
        """Вызвать метод Telegram API и вернуть поле result."""
        url = BASE_URL + self.token + "/" + method

        try:
            response = requests.post(url, json=payload, timeout=timeout)
        except requests.RequestException as error:
            raise TelegramError("сеть: " + str(error)) from error

        try:
            answer = response.json()
        except ValueError as error:
            raise TelegramError("ответ не JSON: " + response.text[:200]) from error

        if not answer.get("ok"):
            raise TelegramError("telegram: " + str(answer.get("description", "?")))

        return answer.get("result")

    # ---- получение сообщений ----

    def get_updates(self, offset, timeout=25):
        """Long polling: висим до 25 секунд, ждём новые сообщения."""
        return self.call(
            "getUpdates",
            {"offset": offset, "timeout": timeout},
            timeout=timeout + 15,
        )

    # ---- ответы ----

    def send_message(self, chat_id, text, keyboard=None):
        payload = {"chat_id": chat_id, "text": text}
        if keyboard is not None:
            payload["reply_markup"] = {"inline_keyboard": keyboard}
        return self.call("sendMessage", payload)

    def send_photo(self, chat_id, path):
        """Отправить картинку: файл загружается отдельно, без json."""
        url = BASE_URL + self.token + "/sendPhoto"
        with open(path, "rb") as photo:
            try:
                response = requests.post(
                    url,
                    data={"chat_id": chat_id},
                    files={"photo": photo},
                    timeout=60,
                )
            except requests.RequestException as error:
                raise TelegramError("сеть: " + str(error)) from error

        try:
            answer = response.json()
        except ValueError as error:
            raise TelegramError("ответ не JSON: " + response.text[:200]) from error

        if not answer.get("ok"):
            raise TelegramError("telegram: " + str(answer.get("description", "?")))

        return answer.get("result")

    def answer_callback(self, callback_id):
        """Погасить «часики» на нажатой кнопке."""
        return self.call("answerCallbackQuery", {"callback_query_id": callback_id})
