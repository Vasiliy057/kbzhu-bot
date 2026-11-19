"""Проверки моей части: хранилище, логика бота, график.

Запуск из корня проекта:  python check_my_part.py
Васины тесты живут отдельно в tests/ и пишутся им же.
"""

import os

import bot.handlers as handlers
import storage.db as db
from bot.handlers import handle_update


class FakeTelegram:
    """Вместо настоящего Telegram: запоминаем, что бот хотел отправить."""

    def __init__(self):
        self.messages = []
        self.photos = []
        self.answered = []

    def send_message(self, chat_id, text, keyboard=None):
        self.messages.append(text)

    def send_photo(self, chat_id, path):
        self.photos.append(path)

    def answer_callback(self, callback_id):
        self.answered.append(callback_id)


def message_update(user_id, text):
    return {
        "update_id": 1,
        "message": {"chat": {"id": user_id}, "from": {"id": user_id}, "text": text},
    }


def callback_update(user_id, data):
    return {
        "update_id": 2,
        "callback_query": {
            "id": "callback-1",
            "from": {"id": user_id},
            "data": data,
            "message": {"chat": {"id": user_id}},
        },
    }


def last_message(api):
    return api.messages[-1]


def fake_chart(eaten, targets, path, title="Сегодня"):
    """Быстрая замена графика, если matplotlib не установлен."""
    folder = os.path.dirname(path)
    if folder and not os.path.exists(folder):
        os.makedirs(folder)
    with open(path, "wb") as file:
        file.write(b"fake png")
    return path


try:
    import matplotlib  # noqa: F401

    have_matplotlib = True
except ImportError:
    have_matplotlib = False


# ---------------------------------------------------------------- хранилище

if not os.path.exists("data"):
    os.makedirs("data")
db_file = os.path.join("data", "check_test.db")
if os.path.exists(db_file):
    os.remove(db_file)
conn = db.connect(db_file)
db.create_tables(conn)

profile = {
    "sex": "м",
    "weight": 74.0,
    "height": 180.0,
    "age": 18,
    "activity": "средняя",
    "calories": 2759,
    "protein": 133.2,
    "fat": 66.6,
    "carbs": 406.7,
}
db.save_profile(conn, 1, profile)
assert db.get_profile(conn, 1)["calories"] == 2759
assert db.get_profile(conn, 2) is None
print("хранилище: профиль сохраняется и читается")

kbju = {"calories": 165.0, "protein": 6.8, "fat": 2.0, "carbs": 32.0}
db.add_entry(conn, 1, "2026-11-19", "гречка", 150, kbju)
db.add_entry(conn, 1, "2026-11-19", "яйцо", 100, kbju)
assert len(db.entries_for_day(conn, 1, "2026-11-19")) == 2
assert db.entries_for_day(conn, 1, "2026-11-20") == []
assert db.delete_last_entry(conn, 1, "2026-11-19") is True
assert len(db.entries_for_day(conn, 1, "2026-11-19")) == 1
assert db.delete_last_entry(conn, 1, "2026-11-20") is False
print("хранилище: дневник пишется, читается по дню и удаляется")

# ---------------------------------------------------------------- диалог бота

handlers.PENDING.clear()
handlers.CHART_PATH = os.path.join("data", "chart_{user_id}.png")
if not have_matplotlib:
    handlers.make_day_chart = fake_chart

api = FakeTelegram()
user = 42

handle_update(api, conn, message_update(user, "/start"))
assert "Привет" in last_message(api)

handle_update(api, conn, callback_update(user, "profile"))
assert "Шаг 1 из 5" in last_message(api)

handle_update(api, conn, callback_update(user, "sex:м"))
assert "Вес" in last_message(api)

handle_update(api, conn, message_update(user, "abc"))
assert "Вес — число" in last_message(api)

handle_update(api, conn, message_update(user, "74"))
assert "Рост" in last_message(api)

handle_update(api, conn, message_update(user, "180"))
assert "Возраст" in last_message(api)

handle_update(api, conn, message_update(user, "18"))
assert "Шаг 5 из 5" in last_message(api)

handle_update(api, conn, callback_update(user, "activity:средняя"))
assert "Норма" in last_message(api)

saved = db.get_profile(conn, user)
assert saved is not None
assert 2600 < saved["calories"] < 2900, saved["calories"]
print("диалог: профиль заполняется за 5 шагов, неверный ввод переспрашивается")

handle_update(api, conn, message_update(user, "гречка 150"))
assert "Записал" in last_message(api)
assert "гречка" in last_message(api)

handle_update(api, conn, message_update(user, "гречка abc"))
assert "Не разобрал" in last_message(api)

handle_update(api, conn, message_update(user, "непонятно"))
assert "Не разобрал" in last_message(api)

handle_update(api, conn, message_update(user, "суп 200"))
assert "Не разобрал" in last_message(api)
print("дневник: запись еды, непонятный ввод объясняется")

handle_update(api, conn, callback_update(user, "today"))
assert "Сегодня:" in last_message(api)
assert "Записи:" in last_message(api)

handle_update(api, conn, callback_update(user, "chart"))
assert len(api.photos) == 1
assert os.path.getsize(api.photos[0]) > 0

handle_update(api, conn, callback_update(user, "menu"))
assert "Меню на остаток дня" in last_message(api)

handle_update(api, conn, message_update(user, "/cancel"))
assert "Отменил" in last_message(api)
print("кнопки: итоги, график и меню отвечают")

stranger = 99
handle_update(api, conn, message_update(stranger, "гречка 150"))
assert "Сначала заполни профиль" in last_message(api)
print("бот: без профиля не пишет еду, а просит профиль")

# ---------------------------------------------------------------- график

if have_matplotlib:
    real_path = os.path.join("data", "real_chart.png")
    handlers.make_day_chart(
        {"calories": 1200, "protein": 80, "fat": 40, "carbs": 150},
        saved,
        real_path,
        title="Проверка",
    )
    assert os.path.getsize(real_path) > 1000
    print("график: настоящий PNG на matplotlib построен")
else:
    print("график: matplotlib не установлен, проверка графика пропущена")

print()
print("все проверки моей части прошли")
