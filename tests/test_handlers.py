"""Диалог и кнопки: профиль с целью, дневник, итоги, график и меню."""

import os
import sqlite3
from pathlib import Path

import pytest

import bot.handlers as handlers
import storage.db as db
from helpers import FakeTelegram, callback_update, last_message, message_update

USER = 42
STRANGER = 99

# profile() считает норму для 74 кг, 180 см, 18 лет, средняя активность.
# При цели «похудеть» норма ниже расхода, при «набрать» — выше.
GOAL_CALORIES = [
    ("похудеть", 2300, 2400),
    ("поддерживать", 2700, 2820),
    ("набрать", 3000, 3100),
]


@pytest.fixture(autouse=True)
def empty_pending() -> None:
    """Каждый тест начинает с пустого диалога."""
    handlers.PENDING.clear()
    yield
    handlers.PENDING.clear()


@pytest.fixture(autouse=True)
def chart_in_tmp(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """График пишем в папку теста, а не в charts/out проекта."""
    monkeypatch.setattr(
        handlers, "CHART_PATH", os.path.join(str(tmp_path), "chart_{user_id}.png")
    )


def fill_profile(
    api: FakeTelegram,
    conn: sqlite3.Connection,
    user: int = USER,
    goal: str = "похудеть",
) -> None:
    """Пройти все шесть шагов профиля до конца."""
    handlers.handle_update(api, conn, callback_update(user, "profile"))
    handlers.handle_update(api, conn, callback_update(user, "sex:м"))
    handlers.handle_update(api, conn, message_update(user, "74"))
    handlers.handle_update(api, conn, message_update(user, "180"))
    handlers.handle_update(api, conn, message_update(user, "18"))
    handlers.handle_update(api, conn, callback_update(user, "activity:средняя"))
    handlers.handle_update(api, conn, callback_update(user, f"goal:{goal}"))


def test_start_greets(api: FakeTelegram, conn: sqlite3.Connection) -> None:
    handlers.handle_update(api, conn, message_update(USER, "/start"))

    assert "Привет" in last_message(api)


def test_profile_dialog_has_six_steps(api: FakeTelegram, conn: sqlite3.Connection) -> None:
    handlers.handle_update(api, conn, callback_update(USER, "profile"))
    assert "Шаг 1 из 6" in last_message(api)

    handlers.handle_update(api, conn, callback_update(USER, "sex:м"))
    assert "Шаг 2 из 6" in last_message(api)

    handlers.handle_update(api, conn, message_update(USER, "74"))
    assert "Шаг 3 из 6" in last_message(api)

    handlers.handle_update(api, conn, message_update(USER, "180"))
    assert "Шаг 4 из 6" in last_message(api)

    handlers.handle_update(api, conn, message_update(USER, "18"))
    assert "Шаг 5 из 6" in last_message(api)

    handlers.handle_update(api, conn, callback_update(USER, "activity:средняя"))
    assert "Шаг 6 из 6" in last_message(api)
    assert "цель" in last_message(api).lower()


@pytest.mark.parametrize("text", ["abc", "400", "-5"])
def test_wrong_weight_asked_again(
    api: FakeTelegram, conn: sqlite3.Connection, text: str
) -> None:
    handlers.handle_update(api, conn, callback_update(USER, "profile"))
    handlers.handle_update(api, conn, callback_update(USER, "sex:м"))

    handlers.handle_update(api, conn, message_update(USER, text))

    assert "Вес — число" in last_message(api)


def test_message_without_text_is_rejected(api: FakeTelegram, conn: sqlite3.Connection) -> None:
    """Стикер или фото без подписи: текста нет, разбирать нечего."""
    handlers.handle_update(
        api,
        conn,
        {"update_id": 3, "message": {"chat": {"id": USER}, "from": {"id": USER}}},
    )

    assert "только текст" in last_message(api)


def test_goal_step_expects_button(api: FakeTelegram, conn: sqlite3.Connection) -> None:
    handlers.handle_update(api, conn, callback_update(USER, "profile"))
    handlers.handle_update(api, conn, callback_update(USER, "sex:м"))
    handlers.handle_update(api, conn, message_update(USER, "74"))
    handlers.handle_update(api, conn, message_update(USER, "180"))
    handlers.handle_update(api, conn, message_update(USER, "18"))
    handlers.handle_update(api, conn, callback_update(USER, "activity:средняя"))

    handlers.handle_update(api, conn, message_update(USER, "похудеть"))

    assert "Выбери цель кнопками" in last_message(api)


@pytest.mark.parametrize("goal, low, high", GOAL_CALORIES)
def test_goal_changes_calories(
    api: FakeTelegram, conn: sqlite3.Connection, goal: str, low: int, high: int
) -> None:
    fill_profile(api, conn, goal=goal)

    saved = db.get_profile(conn, USER)

    assert saved is not None
    assert saved["goal"] == goal
    assert low < saved["calories"] < high


def test_profile_saved_with_goal(api: FakeTelegram, conn: sqlite3.Connection) -> None:
    fill_profile(api, conn)

    saved = db.get_profile(conn, USER)

    assert saved is not None
    assert saved["sex"] == "м"
    assert saved["weight"] == 74.0
    assert saved["height"] == 180.0
    assert saved["age"] == 18
    assert saved["activity"] == "средняя"
    assert saved["goal"] == "похудеть"
    assert "Норма" in last_message(api)


def test_food_is_logged(api: FakeTelegram, conn: sqlite3.Connection) -> None:
    fill_profile(api, conn)

    handlers.handle_update(api, conn, message_update(USER, "гречка 150"))

    assert "Записал" in last_message(api)
    entries = db.entries_for_day(conn, USER, handlers.today())
    assert len(entries) == 1
    assert entries[0]["food"] == "гречка"
    assert entries[0]["grams"] == 150.0


@pytest.mark.parametrize("text", ["гречка abc", "непонятно", "суп 200", "гречка 0"])
def test_bad_food_explained(
    api: FakeTelegram, conn: sqlite3.Connection, text: str
) -> None:
    fill_profile(api, conn)

    handlers.handle_update(api, conn, message_update(USER, text))

    assert "Не разобрал" in last_message(api)
    assert "Пример: гречка 150" in last_message(api)


def test_today_shows_entries(api: FakeTelegram, conn: sqlite3.Connection) -> None:
    fill_profile(api, conn)
    handlers.handle_update(api, conn, message_update(USER, "гречка 150"))

    handlers.handle_update(api, conn, callback_update(USER, "today"))

    text = last_message(api)
    assert "Сегодня:" in text
    assert "Записи:" in text
    assert "гречка 150 г" in text


def test_menu_shown(api: FakeTelegram, conn: sqlite3.Connection) -> None:
    fill_profile(api, conn)

    handlers.handle_update(api, conn, callback_update(USER, "menu"))

    assert "Меню на остаток дня" in last_message(api)


def test_chart_sends_photo(
    api: FakeTelegram, conn: sqlite3.Connection, monkeypatch: pytest.MonkeyPatch
) -> None:
    fill_profile(api, conn)

    def fake_chart(
        eaten: dict[str, float],
        targets: dict[str, float],
        path: str,
        title: str = "Сегодня",
    ) -> str:
        """Быстрый график без matplotlib: нужен только файл по пути."""
        with open(path, "wb") as file:
            file.write(b"fake png")
        return path

    monkeypatch.setattr(handlers, "make_day_chart", fake_chart)

    handlers.handle_update(api, conn, callback_update(USER, "chart"))

    assert len(api.photos) == 1
    assert os.path.getsize(api.photos[0]) > 0


def test_without_profile_asks_for_profile(
    api: FakeTelegram, conn: sqlite3.Connection
) -> None:
    handlers.handle_update(api, conn, message_update(STRANGER, "гречка 150"))

    assert "Сначала заполни профиль" in last_message(api)


def test_activity_without_profile_asks_for_profile(
    api: FakeTelegram, conn: sqlite3.Connection
) -> None:
    handlers.handle_update(api, conn, callback_update(STRANGER, "activity:средняя"))

    assert "Сначала заполни профиль" in last_message(api)


def test_cancel_stops_dialog(api: FakeTelegram, conn: sqlite3.Connection) -> None:
    handlers.handle_update(api, conn, callback_update(USER, "profile"))

    handlers.handle_update(api, conn, message_update(USER, "/cancel"))

    assert "Отменил" in last_message(api)
    assert USER not in handlers.PENDING
