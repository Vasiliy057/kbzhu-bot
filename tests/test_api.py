"""Общение с Telegram: адрес, кнопки, ошибки. Сеть не нужна.

Вместо requests.post подставляем свою функцию: она запоминает запрос
и отдаёт заготовленный ответ. Настоящий Telegram здесь не участвует.
"""

from pathlib import Path
from typing import Any

import pytest
import requests

from bot.api import Telegram, TelegramError


class FakeResponse:
    """Ответ requests, у которого можно взять .json()."""

    def __init__(self, payload: Any) -> None:
        self.payload = payload
        self.text = ""

    def json(self) -> Any:
        if isinstance(self.payload, ValueError):
            raise self.payload
        return self.payload


class BrokenJson:
    """Метка: ответ, у которого .json() падает (так бывает при сбое)."""


class FakeRequests:
    """Подменяет requests.post: запоминает вызов и отдаёт заранее ответ."""

    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []
        self.answers: list[Any] = []

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(requests, "post", self.post)

    def post(
        self,
        url: str,
        json: Any = None,
        data: Any = None,
        files: Any = None,
        timeout: int | None = None,
    ) -> FakeResponse:
        self.calls.append(
            {"url": url, "json": json, "data": data, "files": files, "timeout": timeout}
        )
        answer = self.answers.pop(0)
        if isinstance(answer, BrokenJson):
            return FakeResponse(ValueError("no json"))
        if isinstance(answer, Exception):
            raise answer
        return FakeResponse(answer)


@pytest.fixture
def post_fake(monkeypatch: pytest.MonkeyPatch) -> FakeRequests:
    fake = FakeRequests()
    fake.install(monkeypatch)
    return fake


@pytest.fixture
def telegram() -> Telegram:
    return Telegram("123:ABC")


def test_get_updates_builds_url(post_fake: FakeRequests, telegram: Telegram) -> None:
    post_fake.answers = [{"ok": True, "result": [{"update_id": 1}]}]

    assert telegram.get_updates(0) == [{"update_id": 1}]

    call = post_fake.calls[-1]
    assert call["url"].endswith("/bot123:ABC/getUpdates")
    assert call["json"]["offset"] == 0


def test_get_updates_returns_empty_list(
    post_fake: FakeRequests, telegram: Telegram
) -> None:
    """Telegram может ответить result: null — бот не должен падать."""
    post_fake.answers = [{"ok": True, "result": None}]

    assert telegram.get_updates(0) == []


def test_send_message_with_keyboard(
    post_fake: FakeRequests, telegram: Telegram
) -> None:
    post_fake.answers = [{"ok": True, "result": {"message_id": 1}}]

    telegram.send_message(7, "привет", [[{"text": "Итоги", "callback_data": "today"}]])

    payload = post_fake.calls[-1]["json"]
    assert payload["reply_markup"]["inline_keyboard"][0][0]["callback_data"] == "today"


def test_send_message_without_keyboard(
    post_fake: FakeRequests, telegram: Telegram
) -> None:
    post_fake.answers = [{"ok": True, "result": {"message_id": 1}}]

    telegram.send_message(7, "привет")

    assert "reply_markup" not in post_fake.calls[-1]["json"]


def test_telegram_error(post_fake: FakeRequests, telegram: Telegram) -> None:
    post_fake.answers = [{"ok": False, "description": "Bad Request: chat not found"}]

    with pytest.raises(TelegramError, match="chat not found"):
        telegram.send_message(7, "привет")


def test_network_error(post_fake: FakeRequests, telegram: Telegram) -> None:
    post_fake.answers = [requests.ConnectionError("connection refused")]

    with pytest.raises(TelegramError, match="сеть"):
        telegram.get_updates(0)


def test_bad_json(post_fake: FakeRequests, telegram: Telegram) -> None:
    post_fake.answers = [BrokenJson()]

    with pytest.raises(TelegramError, match="не JSON"):
        telegram.send_message(7, "привет")


def test_send_photo_uploads_file(
    post_fake: FakeRequests, telegram: Telegram, tmp_path: Path
) -> None:
    picture = tmp_path / "day.png"
    picture.write_bytes(b"fake png")
    post_fake.answers = [{"ok": True, "result": {"message_id": 2}}]

    telegram.send_photo(7, str(picture))

    call = post_fake.calls[-1]
    assert call["url"].endswith("/sendPhoto")
    assert call["data"]["chat_id"] == 7
    assert "photo" in call["files"]
    assert call["json"] is None
