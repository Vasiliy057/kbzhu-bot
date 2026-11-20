"""Логика бота: что ответить на сообщение и на нажатие кнопки.

Три задачи этого модуля:
- вести диалог заполнения профиля
  (пол → вес → рост → возраст → активность → цель);
- записывать еду словами «гречка 150» и показывать итоги дня;
- отдавать график и меню, которые считаются в других модулях.
"""

import datetime
import os
import sqlite3
from typing import Any

import storage.db as db
from bot import keyboards
from bot.api import Telegram
from charts.day_chart import make_day_chart

# Васина часть. Пока пакета nutrition нет — берём временные заглушки.
try:
    from nutrition import day_totals, food_names, menu, parse_food, portion, targets
except ImportError:
    from nutrition_stub import day_totals, food_names, menu, parse_food, portion, targets

# Кто сейчас в каком шаге диалога: user_id -> {"step": ..., данные профиля}
PENDING: dict[int, dict[str, Any]] = {}

CHART_PATH = os.path.join("charts", "out", "day_{user_id}.png")

# Что обязательно должно быть в профиле к концу диалога.
PROFILE_KEYS = ["sex", "weight", "height", "age", "activity", "goal"]

# Сколько всего шагов в диалоге профиля.
STEPS = 6

# Как показать цель человеку (в базе лежит короткое слово).
GOAL_TEXT = {
    "похудеть": "похудеть",
    "поддерживать": "удержать вес",
    "набрать": "набрать вес",
}


def today() -> str:
    """Сегодняшняя дата строкой — по ней записи дневника делятся на дни."""
    return datetime.date.today().isoformat()


def step_text(number: int) -> str:
    """Подпись шага: «Шаг 2 из 6.» Нумерация одна на все сообщения."""
    return f"Шаг {number} из {STEPS}."


# ---------------------------------------------------------------- разбор входа


def handle_update(
    api: Telegram,
    conn: sqlite3.Connection,
    update: dict[str, Any],
) -> None:
    """Одно обновление от Telegram: либо сообщение, либо нажатие кнопки."""
    if "callback_query" in update:
        handle_callback(api, conn, update["callback_query"])
    elif "message" in update:
        handle_message(api, conn, update["message"])


def handle_message(
    api: Telegram,
    conn: sqlite3.Connection,
    message: dict[str, Any],
) -> None:
    """Текст от человека: команда, шаг профиля или запись еды."""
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


def handle_callback(
    api: Telegram,
    conn: sqlite3.Connection,
    callback: dict[str, Any],
) -> None:
    """Нажатие кнопки: callback_data начинается с имени кнопки."""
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
        api.send_message(chat_id, f"{step_text(2)} Вес в кг, например 74")
    elif data.startswith("activity:"):
        state = PENDING.get(user_id)
        if state is None:
            api.send_message(
                chat_id, "Сначала заполни профиль: /profile", keyboards.main_menu()
            )
            return
        state["activity"] = data.split(":", 1)[1]
        state["step"] = "goal"
        api.send_message(
            chat_id,
            f"{step_text(6)} Какая цель?",
            keyboards.goal_menu(),
        )
    elif data.startswith("goal:"):
        state = PENDING.get(user_id)
        if state is None:
            api.send_message(
                chat_id, "Сначала заполни профиль: /profile", keyboards.main_menu()
            )
            return
        state["goal"] = data.split(":", 1)[1]
        finish_profile(api, conn, chat_id, user_id)


# ---------------------------------------------------------------- профиль


def start_profile(
    api: Telegram,
    conn: sqlite3.Connection,
    chat_id: int,
    user_id: int,
) -> None:
    """Начать диалог профиля с самого первого шага."""
    PENDING[user_id] = {"step": "sex"}
    api.send_message(chat_id, f"{step_text(1)} Твой пол?", keyboards.sex_menu())


def read_number(text: str, low: float, high: float) -> float | None:
    """Вернуть число из текста или None, если это не подходящее число."""
    try:
        value = float(text.replace(",", "."))
    except ValueError:
        return None
    if value < low or value > high:
        return None
    return value


def continue_profile(
    api: Telegram,
    conn: sqlite3.Connection,
    chat_id: int,
    user_id: int,
    text: str,
) -> None:
    """Принять ответ на текущий шаг профиля и спросить следующий."""
    state = PENDING[user_id]
    step = state["step"]

    if step == "weight":
        value = read_number(text, 30, 300)
        if value is None:
            api.send_message(chat_id, "Вес — число в кг, например 74 или 74.5")
            return
        state["weight"] = value
        state["step"] = "height"
        api.send_message(chat_id, f"{step_text(3)} Рост в см, например 180")

    elif step == "height":
        value = read_number(text, 120, 230)
        if value is None:
            api.send_message(chat_id, "Рост — число в см, например 180")
            return
        state["height"] = value
        state["step"] = "age"
        api.send_message(chat_id, f"{step_text(4)} Возраст в годах, например 18")

    elif step == "age":
        value = read_number(text, 10, 100)
        if value is None:
            api.send_message(chat_id, "Возраст — целое число лет, например 18")
            return
        state["age"] = int(value)
        state["step"] = "activity"
        api.send_message(
            chat_id,
            f"{step_text(5)} Насколько ты активен?",
            keyboards.activity_menu(),
        )

    elif step == "goal":
        # На этом шаге ждём кнопку, а не текст.
        api.send_message(chat_id, "Выбери цель кнопками ниже.", keyboards.goal_menu())

    else:
        # Шаги «пол» и «активность» тоже заполняются кнопками.
        api.send_message(
            chat_id,
            "Жду нажатие кнопки выше. Начать заново: /profile",
        )


def finish_profile(
    api: Telegram,
    conn: sqlite3.Connection,
    chat_id: int,
    user_id: int,
) -> None:
    """Собрать профиль, посчитать норму, сохранить и показать итог."""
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

    profile: db.Profile = {
        "sex": state["sex"],
        "weight": state["weight"],
        "height": state["height"],
        "age": state["age"],
        "activity": state["activity"],
        "goal": state["goal"],
    }
    norms = targets(profile)
    profile["calories"] = norms["calories"]
    profile["protein"] = norms["protein"]
    profile["fat"] = norms["fat"]
    profile["carbs"] = norms["carbs"]

    db.save_profile(conn, user_id, profile)
    api.send_message(
        chat_id,
        f"{profile_text(profile)}\n\nТеперь пиши еду так: гречка 150",
        keyboards.main_menu(),
    )


def profile_text(profile: db.Profile) -> str:
    """Текст профиля для сообщения в чат."""
    if profile["sex"] == "м":
        sex = "мужской"
    else:
        sex = "женский"
    goal = GOAL_TEXT.get(profile["goal"], profile["goal"])
    return (
        f"Профиль: {sex}, {grams_text(profile['weight'])} кг, "
        f"{grams_text(profile['height'])} см, {profile['age']} лет, "
        f"активность {profile['activity']}, цель — {goal}.\n"
        f"Норма: {round_text(profile['calories'])} ккал, "
        f"белки {round_text(profile['protein'])} г, "
        f"жиры {round_text(profile['fat'])} г, "
        f"углеводы {round_text(profile['carbs'])} г."
    )


# ---------------------------------------------------------------- дневник


def add_food(
    api: Telegram,
    conn: sqlite3.Connection,
    chat_id: int,
    user_id: int,
    text: str,
) -> None:
    """Записать съеденное и показать, сколько осталось до нормы."""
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
            f"Не разобрал: {error}\n"
            "Пример: гречка 150\n"
            f"Знаю такие продукты: {', '.join(food_names())}",
        )
        return

    db.add_entry(conn, user_id, today(), name, grams, kbju)
    api.send_message(
        chat_id,
        f"Записал: {name}, {grams_text(grams)} г\n\n"
        f"{summary_text(profile, eaten_today(conn, user_id))}",
        keyboards.main_menu(),
    )


def eaten_today(conn: sqlite3.Connection, user_id: int) -> dict[str, float]:
    """Сколько КБЖУ человек уже съел за сегодня."""
    entries = db.entries_for_day(conn, user_id, today())
    return day_totals(entries)


def summary_text(profile: db.Profile, eaten: dict[str, float]) -> str:
    """Съедено и осталось по каждому из четырёх показателей."""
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
            f"{label}: {round_text(eaten_value)} из {round_text(norm)}, "
            f"осталось {round_text(left)}"
        )
    return "\n".join(lines)


def send_today(
    api: Telegram,
    conn: sqlite3.Connection,
    chat_id: int,
    user_id: int,
) -> None:
    """Итоги дня и список записей."""
    profile = db.get_profile(conn, user_id)
    if profile is None:
        api.send_message(
            chat_id, "Сначала заполни профиль: /profile", keyboards.main_menu()
        )
        return

    entries = db.entries_for_day(conn, user_id, today())
    text = summary_text(profile, day_totals(entries))

    if entries:
        lines = [text, "", "Записи:"]
        for entry in entries:
            lines.append(
                f"- {entry['food']} {grams_text(entry['grams'])} г "
                f"({round_text(entry['calories'])} ккал)"
            )
        text = "\n".join(lines)

    api.send_message(chat_id, text, keyboards.main_menu())


# ---------------------------------------------------------------- график и меню


def send_chart(
    api: Telegram,
    conn: sqlite3.Connection,
    chat_id: int,
    user_id: int,
) -> None:
    """Построить график за день и отправить его картинкой."""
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
        api.send_message(chat_id, f"Не смог построить график: {error}")
        return

    api.send_photo(chat_id, path)


def send_menu(
    api: Telegram,
    conn: sqlite3.Connection,
    chat_id: int,
    user_id: int,
) -> None:
    """Что добрать из остатка калорий."""
    profile = db.get_profile(conn, user_id)
    if profile is None:
        api.send_message(
            chat_id, "Сначала заполни профиль: /profile", keyboards.main_menu()
        )
        return

    lines = menu(profile, eaten_today(conn, user_id))
    text = "\n".join(["Меню на остаток дня:", *lines])
    api.send_message(chat_id, text, keyboards.main_menu())


# ---------------------------------------------------------------- мелочи


def round_text(value: float) -> str:
    """Число без лишних нулей: 2700.0 -> «2700», 66.6 -> «66.6»."""
    if value == int(value):
        return str(int(value))
    return str(round(value, 1))


def grams_text(grams: float) -> str:
    """150.0 -> «150», 74.5 -> «74.5»."""
    return round_text(grams)
