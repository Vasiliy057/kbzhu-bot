"""Проверяем диалог с ботом без Telegram: база в памяти, ответы через handle_text."""

from pathlib import Path
from sqlite3 import Connection

from bot.handlers import handle_text
from storage import db


def fill_profile(conn: Connection, user_id: int) -> str:
    answers = ["👤 Профиль", "мужской", "70", "175", "20", "средняя", "поддерживать"]
    for text in answers:
        answer = handle_text(conn, user_id, text)
    return answer.text


def test_profile_shows_bmi_and_norm() -> None:
    conn = db.connect(":memory:")
    text = fill_profile(conn, 1)
    assert "ИМТ: 22.9 (норма)" in text
    assert "2633 ккал" in text
    assert db.get_profile(conn, 1)["goal"] == "поддерживать"


def test_profile_bad_input_asks_again() -> None:
    conn = db.connect(":memory:")
    handle_text(conn, 2, "👤 Профиль")
    assert "кнопок" in handle_text(conn, 2, "мужчина").text
    handle_text(conn, 2, "женский")
    assert "Вес" in handle_text(conn, 2, "семьдесят").text
    # «nan» раньше принимался как вес и ронял бота на последнем шаге анкеты
    assert "Вес" in handle_text(conn, 2, "nan").text
    handle_text(conn, 2, "60")
    handle_text(conn, 2, "165")
    # возраст 12 раньше ломал бота, теперь просто просим ввести заново
    assert "Возраст" in handle_text(conn, 2, "12").text
    assert "Шаг 5" in handle_text(conn, 2, "25").text


def test_cancel_profile() -> None:
    conn = db.connect(":memory:")
    handle_text(conn, 3, "👤 Профиль")
    handle_text(conn, 3, "🚫 Отмена")
    assert db.get_profile(conn, 3) is None
    assert "Сначала заполните профиль" in handle_text(conn, 3, "гречка 100").text


def test_add_food_and_summary() -> None:
    conn = db.connect(":memory:")
    fill_profile(conn, 4)
    text = handle_text(conn, 4, "Гречка 100").text
    assert "Записал: гречка, 100 г, 313 ккал" in text
    assert "Калории: 313 из 2633 ккал, осталось 2320" in text
    assert "гречка 100 г" in handle_text(conn, 4, "📊 Итоги дня").text


def test_unknown_food_and_bad_grams() -> None:
    conn = db.connect(":memory:")
    fill_profile(conn, 5)
    assert "нет в таблице" in handle_text(conn, 5, "пицца 100").text
    assert "Не нашёл вес" in handle_text(conn, 5, "гречка много").text
    assert db.entries_for_day(conn, 5, "2000-01-01") == []


def test_delete_last() -> None:
    conn = db.connect(":memory:")
    fill_profile(conn, 6)
    assert "нечего удалять" in handle_text(conn, 6, "❌ Удалить последнее").text
    handle_text(conn, 6, "банан 120")
    assert "банан" in handle_text(conn, 6, "❌ Удалить последнее").text
    assert "ничего не записано" in handle_text(conn, 6, "📊 Итоги дня").text


def test_menu() -> None:
    conn = db.connect(":memory:")
    fill_profile(conn, 7)
    text = handle_text(conn, 7, "🥗 Меню на день").text
    assert "Осталось 2633 ккал" in text
    handle_text(conn, 7, "шоколад молочный 500")
    assert "уже набрана" in handle_text(conn, 7, "🥗 Меню на день").text


def test_chart_is_png() -> None:
    conn = db.connect(":memory:")
    fill_profile(conn, 8)
    handle_text(conn, 8, "яблоко 200")
    answer = handle_text(conn, 8, "📈 График")
    assert answer.photo is not None
    with open(answer.photo, "rb") as file:
        assert file.read(4) == b"\x89PNG"
    answer.photo.unlink()


def test_profile_saved_in_file_database() -> None:
    conn = db.connect("data/test.db")
    fill_profile(conn, 9)
    conn.close()
    conn = db.connect("data/test.db")
    assert db.get_profile(conn, 9)["weight"] == 70
    conn.close()
    Path("data/test.db").unlink()
