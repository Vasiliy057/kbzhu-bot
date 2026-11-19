"""Логика бота: что ответить на сообщение и на нажатие кнопки.

Три задачи этого модуля:
- вести диалог заполнения профиля (пол → вес → рост → возраст → активность);
- записывать еду словами «гречка 150» и показывать итоги дня;
- отдавать график и меню, которые считаются в других модулях.
"""

import datetime
import os

import storage.db as db
from bot import keyboards
from charts.day_chart import make_day_chart

# Васина часть. Пока пакета nutrition нет — берём временные заглушки.
try:
    from nutrition import day_totals, food_names, menu, parse_food, portion, targets
except ImportError:
    from nutrition_stub import day_totals, food_names, menu, parse_food, portion, targets


# Кто сейчас в каком шаге диалога: user_id -> {"step": ..., данные профиля}
PENDING = {}

CHART_PATH = os.path.join("charts", "out", "day_{user_id}.png")

PROFILE_KEYS = ["sex", "weight", "height", "age", "activity"]


def today():
    return datetime.date.today().isoformat()


# ---------------------------------------------------------------- разбор входа


def handle_update(api, conn, update):
    """Одно обновление от Telegram: либо сообщение, либо нажатие кнопки."""
    if "callback_query" in update:
        handle_callback(api, conn, update["callback_query"])
    elif "message" in update:
        handle_message(api, conn, update["message"])


def handle_message(api, conn, message):
    chat_id = message["chat"]["id"]
    user_id = message["from"]["id"]
    text = message.get("text", "").strip()

    if not text:
        api.send_message(chat_id, "Пока понимаю только текст и кнопки.")
    elif text in ("/start", "/help"):
        PENDING.pop(user_id, None)
        api.send_message(
            chat_id,
            "Привет! Считаю калории и БЖУ.\n"
            "1. Заполни профиль.\n"
            "2. Пиши еду так: гречка 150\n"
            "3. Смотри итоги и график кнопками ниже.",
            keyboards.main_menu(),
        )
    elif text == "/profile":
        start_profile(api, conn, chat_id, user_id)
    elif text == "/today":
        send_today(api, conn, chat_id, user_id)
    elif text == "/cancel":
        PENDING.pop(user_id, None)
        api.send_message(chat_id, "Отменил ввод.", keyboards.main_menu())
    elif user_id in PENDING:
        continue_profile(api, conn, chat_id, user_id, text)
    else:
        add_food(api, conn, chat_id, user_id, text)


def handle_callback(api, conn, callback):
    user_id = callback["from"]["id"]
    chat_id = callback["message"]["chat"]["id"]
    data = callback["data"]
    api.answer_callback(callback["id"])

    if data == "profile":
        start_profile(api, conn, chat_id, user_id)
    elif data == "add":
        api.send_message(
            chat_id,
            "Напиши, что съел: название и граммы, например «гречка 150».",
        )
    elif data == "today":
        send_today(api, conn, chat_id, user_id)
    elif data == "chart":
        send_chart(api, conn, chat_id, user_id)
    elif data == "menu":
        send_menu(api, conn, chat_id, user_id)
    elif data.startswith("sex:"):
        state = PENDING.setdefault(user_id, {})
        state["sex"] = data.split(":", 1)[1]
        state["step"] = "weight"
        api.send_message(chat_id, "Шаг 2 из 5. Вес в кг, например 74")
    elif data.startswith("activity:"):
        state = PENDING.get(user_id)
        if state is None:
            api.send_message(
                chat_id, "Сначала заполни профиль: /profile", keyboards.main_menu()
            )
            return
        state["activity"] = data.split(":", 1)[1]
        finish_profile(api, conn, chat_id, user_id)


# ---------------------------------------------------------------- профиль


def start_profile(api, conn, chat_id, user_id):
    PENDING[user_id] = {"step": "sex"}
    api.send_message(chat_id, "Шаг 1 из 5. Твой пол?", keyboards.sex_menu())


def read_number(text, low, high):
    """Вернуть число из текста или None, если это не подходящее число."""
    try:
        value = float(text.replace(",", "."))
    except ValueError:
        return None
    if value < low or value > high:
        return None
    return value


def continue_profile(api, conn, chat_id, user_id, text):
    state = PENDING[user_id]
    step = state["step"]

    if step == "weight":
        value = read_number(text, 30, 300)
        if value is None:
            api.send_message(chat_id, "Вес — число в кг, например 74 или 74.5")
            return
        state["weight"] = value
        state["step"] = "height"
        api.send_message(chat_id, "Шаг 3 из 5. Рост в см, например 180")

    elif step == "height":
        value = read_number(text, 120, 230)
        if value is None:
            api.send_message(chat_id, "Рост — число в см, например 180")
            return
        state["height"] = value
        state["step"] = "age"
        api.send_message(chat_id, "Шаг 4 из 5. Возраст в годах, например 18")

    elif step == "age":
        value = read_number(text, 10, 100)
        if value is None:
            api.send_message(chat_id, "Возраст — целое число лет, например 18")
            return
        state["age"] = int(value)
        state["step"] = "activity"
        api.send_message(
            chat_id,
            "Шаг 5 из 5. Насколько ты активен?",
            keyboards.activity_menu(),
        )

    else:
        api.send_message(chat_id, "Не понял, на каком мы шаге. Начни заново: /profile")


def finish_profile(api, conn, chat_id, user_id):
    state = PENDING.pop(user_id, None)
    if state is None:
        api.send_message(chat_id, "Начни профиль заново: /profile", keyboards.main_menu())
        return

    for key in PROFILE_KEYS:
        if key not in state:
            api.send_message(
                chat_id, "Данные потерялись, начни заново: /profile", keyboards.main_menu()
            )
            return

    profile = {
        "sex": state["sex"],
        "weight": state["weight"],
        "height": state["height"],
        "age": state["age"],
        "activity": state["activity"],
    }
    norms = targets(profile)
    profile["calories"] = norms["calories"]
    profile["protein"] = norms["protein"]
    profile["fat"] = norms["fat"]
    profile["carbs"] = norms["carbs"]

    db.save_profile(conn, user_id, profile)
    api.send_message(
        chat_id,
        profile_text(profile) + "\n\nТеперь пиши еду так: гречка 150",
        keyboards.main_menu(),
    )


def profile_text(profile):
    if profile["sex"] == "м":
        sex = "мужской"
    else:
        sex = "женский"
    return (
        "Профиль: " + sex
        + ", " + grams_text(profile["weight"]) + " кг"
        + ", " + grams_text(profile["height"]) + " см"
        + ", " + str(profile["age"]) + " лет"
        + ", активность " + profile["activity"] + ".\n"
        + "Норма: " + round_text(profile["calories"]) + " ккал,"
        + " белки " + round_text(profile["protein"]) + " г,"
        + " жиры " + round_text(profile["fat"]) + " г,"
        + " углеводы " + round_text(profile["carbs"]) + " г."
    )


# ---------------------------------------------------------------- дневник


def add_food(api, conn, chat_id, user_id, text):
    profile = db.get_profile(conn, user_id)
    if profile is None:
        api.send_message(
            chat_id, "Сначала заполни профиль: /profile", keyboards.main_menu()
        )
        return

    try:
        name, grams = parse_food(text)
        kbju = portion(name, grams)
    except ValueError as error:
        api.send_message(
            chat_id,
            "Не разобрал: " + str(error) + "\n"
            "Пример: гречка 150\n"
            "Знаю такие продукты: " + ", ".join(food_names()),
        )
        return

    db.add_entry(conn, user_id, today(), name, grams, kbju)
    api.send_message(
        chat_id,
        "Записал: " + name + ", " + grams_text(grams) + " г\n\n"
        + summary_text(profile, eaten_today(conn, user_id)),
        keyboards.main_menu(),
    )


def eaten_today(conn, user_id):
    entries = db.entries_for_day(conn, user_id, today())
    return day_totals(entries)


def summary_text(profile, eaten):
    labels = [
        ("calories", "ккал"),
        ("protein", "белки"),
        ("fat", "жиры"),
        ("carbs", "углеводы"),
    ]
    lines = ["Сегодня:"]
    for key, label in labels:
        eaten_value = eaten.get(key, 0)
        norm = profile[key]
        left = norm - eaten_value
        lines.append(
            label + ": " + round_text(eaten_value) + " из " + round_text(norm)
            + ", осталось " + round_text(left)
        )
    return "\n".join(lines)


def send_today(api, conn, chat_id, user_id):
    profile = db.get_profile(conn, user_id)
    if profile is None:
        api.send_message(
            chat_id, "Сначала заполни профиль: /profile", keyboards.main_menu()
        )
        return

    entries = db.entries_for_day(conn, user_id, today())
    text = summary_text(profile, day_totals(entries))

    if entries:
        text = text + "\n\nЗаписи:"
        for entry in entries:
            text = (
                text + "\n- " + entry["food"] + " " + grams_text(entry["grams"])
                + " г (" + round_text(entry["calories"]) + " ккал)"
            )

    api.send_message(chat_id, text, keyboards.main_menu())


# ---------------------------------------------------------------- график и меню


def send_chart(api, conn, chat_id, user_id):
    profile = db.get_profile(conn, user_id)
    if profile is None:
        api.send_message(
            chat_id, "Сначала заполни профиль: /profile", keyboards.main_menu()
        )
        return

    path = CHART_PATH.format(user_id=user_id)
    try:
        make_day_chart(eaten_today(conn, user_id), profile, path, title="КБЖУ за сегодня")
    except Exception as error:
        # График — необязательная часть: без него бот должен жить.
        api.send_message(chat_id, "Не смог построить график: " + str(error))
        return

    api.send_photo(chat_id, path)


def send_menu(api, conn, chat_id, user_id):
    profile = db.get_profile(conn, user_id)
    if profile is None:
        api.send_message(
            chat_id, "Сначала заполни профиль: /profile", keyboards.main_menu()
        )
        return

    lines = menu(profile, eaten_today(conn, user_id))
    api.send_message(
        chat_id, "Меню на остаток дня:\n" + "\n".join(lines), keyboards.main_menu()
    )


# ---------------------------------------------------------------- мелочи


def round_text(value):
    """Число без лишних нулей: 2700.0 -> «2700», 66.6 -> «66.6»."""
    if value == int(value):
        return str(int(value))
    return str(round(value, 1))


def grams_text(grams):
    """150.0 -> «150», 74.5 -> «74.5»."""
    return round_text(grams)
