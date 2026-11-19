"""Проверка общения с Telegram без интернета: подменяем модуль requests.

Проверяем только свою логику: адрес запроса, кнопки, отказ Telegram,
сбой сети и мусор вместо JSON. Настоящий Telegram здесь не нужен.
"""

import sys
import types

fake = types.ModuleType("requests")


class RequestException(Exception):
    pass


fake.RequestException = RequestException
fake.answers = []  # очередь заготовленных ответов
fake.calls = []  # что мы «отправили»


class BadJson:
    """Ответ, у которого .json() падает: так Telegram иногда отвечает при сбое."""


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload
        self.text = ""

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


def post(url, json=None, data=None, files=None, timeout=None):
    fake.calls.append({"url": url, "json": json, "data": data, "files": files})
    if not fake.answers:
        raise AssertionError("нет заготовленного ответа")
    answer = fake.answers.pop(0)
    if isinstance(answer, BadJson):
        return FakeResponse(ValueError("no json"))
    if isinstance(answer, Exception):
        raise answer
    return FakeResponse(answer)


fake.post = post
sys.modules["requests"] = fake

from bot.api import Telegram, TelegramError  # noqa: E402

api = Telegram("123:ABC")

# 1) обычный ответ
fake.answers = [{"ok": True, "result": [{"update_id": 1}]}]
assert api.get_updates(0) == [{"update_id": 1}]
assert fake.calls[-1]["url"].endswith("/bot123:ABC/getUpdates")
assert fake.calls[-1]["json"]["offset"] == 0
print("api: getUpdates собирает верный адрес и offset")

# 2) сообщение с inline-кнопками
fake.answers = [{"ok": True, "result": {"message_id": 1}}]
api.send_message(7, "привет", [[{"text": "Итоги", "callback_data": "today"}]])
payload = fake.calls[-1]["json"]
assert payload["reply_markup"]["inline_keyboard"][0][0]["callback_data"] == "today"
print("api: кнопки уходят в reply_markup")

# 3) Telegram ответил ошибкой
fake.answers = [{"ok": False, "description": "Bad Request: chat not found"}]
try:
    api.send_message(7, "привет")
except TelegramError as error:
    assert "chat not found" in str(error)
else:
    raise AssertionError("ожидали TelegramError")
print("api: отказ Telegram превращается в TelegramError")

# 4) сеть недоступна
fake.answers = [RequestException("connection refused")]
try:
    api.get_updates(0)
except TelegramError as error:
    assert "сеть" in str(error)
else:
    raise AssertionError("ожидали TelegramError")
print("api: сбой сети превращается в TelegramError")

# 5) вместо JSON пришёл мусор
fake.answers = [BadJson()]
try:
    api.send_message(7, "привет")
except TelegramError as error:
    assert "не JSON" in str(error)
else:
    raise AssertionError("ожидали TelegramError")
print("api: мусор вместо JSON тоже TelegramError")

print()
print("все проверки связи прошли")
