"""Что бот отвечает на сообщения.

Здесь нет запросов в интернет: handle_text получает текст и возвращает
ответ (Answer), а отправляет его main.py. Поэтому логику можно
проверить тестами без Telegram.
"""

import datetime
from dataclasses import dataclass
from pathlib import Path
from sqlite3 import Connection

from charts.chart import make_chart
from nutrition import body, foods, menu
from storage import db


@dataclass
class Answer:
    text: str
    buttons: list[list[str]] | None = None
    photo: Path | None = None


MAIN_BUTTONS = [
    ["📊 Итоги дня", "📈 График"],
    ["🥗 Меню на день", "❌ Удалить последнее"],
    ["👤 Профиль", "❓ Помощь"],
]
CANCEL_BUTTONS = [["🚫 Отмена"]]
SEX_BUTTONS = [body.SEXES]
ACTIVITY_BUTTONS = [list(body.ACTIVITY)]
GOAL_BUTTONS = [list(body.GOALS)]

HELP_TEXT = (
    "Я считаю калории, белки, жиры и углеводы (КБЖУ).\n\n"
    "1. Нажмите «Профиль» и ответьте на 6 вопросов. Я посчитаю ИМТ и норму на день.\n"
    "2. Пишите, что съели: название и граммы в любом порядке, например «гречка варёная 200» или «200 г гречка варёная».\n"
    "3. «Итоги дня» покажет, сколько съедено и сколько осталось.\n"
    "4. «График» пришлёт картинку, «Меню на день» подскажет, что ещё съесть."
)

FOODS = foods.load_foods()

# Анкеты, которые человек заполняет прямо сейчас: {user_id: {"step": ..., ответы}}.
# Хранятся в памяти, после перезапуска бота анкету надо начать заново.
drafts = {}


def today() -> str:
    return datetime.date.today().isoformat()


def handle_text(conn: Connection, user_id: int, text: str) -> Answer:
    """Главная функция: по тексту сообщения решает, что ответить."""
    text = text.strip()
    if text == "":
        return Answer("Я понимаю только текст.", MAIN_BUTTONS)

    if text in ["/start", "/help", "❓ Помощь"]:
        drafts.pop(user_id, None)
        return Answer(HELP_TEXT, MAIN_BUTTONS)

    if text in ["/profile", "👤 Профиль"]:
        drafts[user_id] = {"step": "sex"}
        return Answer("Шаг 1 из 6. Ваш пол?", SEX_BUTTONS)

    if text == "🚫 Отмена":
        drafts.pop(user_id, None)
        return Answer("Заполнение профиля отменено.", MAIN_BUTTONS)

    if user_id in drafts:
        return profile_step(conn, user_id, text)

    profile = db.get_profile(conn, user_id)
    if profile is None:
        return Answer("Сначала заполните профиль: нажмите «Профиль».", [["👤 Профиль", "❓ Помощь"]])

    if text == "📊 Итоги дня":
        return day_summary(conn, user_id, profile)
    if text == "📈 График":
        return day_chart(conn, user_id, profile)
    if text == "🥗 Меню на день":
        return day_menu(conn, user_id, profile)
    if text == "❌ Удалить последнее":
        return delete_last(conn, user_id)
    return add_food(conn, user_id, profile, text)


# ---------- анкета профиля ----------

def profile_step(conn: Connection, user_id: int, text: str) -> Answer:
    """Один шаг анкеты: проверяем ответ и задаём следующий вопрос."""
    draft = drafts[user_id]
    step = draft["step"]

    if step == "sex":
        if text not in body.SEXES:
            return Answer("Нажмите одну из кнопок.", SEX_BUTTONS)
        draft["sex"] = text
        draft["step"] = "weight"
        return Answer("Шаг 2 из 6. Вес в килограммах, например 70", CANCEL_BUTTONS)

    if step == "weight":
        try:
            draft["weight"] = body.read_weight(text)
        except ValueError as error:
            return Answer(f"Вес: {error}. Попробуйте ещё раз.", CANCEL_BUTTONS)
        draft["step"] = "height"
        return Answer("Шаг 3 из 6. Рост в сантиметрах, например 175", CANCEL_BUTTONS)

    if step == "height":
        try:
            draft["height"] = body.read_height(text)
        except ValueError as error:
            return Answer(f"Рост: {error}. Попробуйте ещё раз.", CANCEL_BUTTONS)
        draft["step"] = "age"
        return Answer("Шаг 4 из 6. Возраст, полных лет", CANCEL_BUTTONS)

    if step == "age":
        try:
            draft["age"] = body.read_age(text)
        except ValueError as error:
            return Answer(f"Возраст: {error}. Попробуйте ещё раз.", CANCEL_BUTTONS)
        draft["step"] = "activity"
        return Answer(
            "Шаг 5 из 6. Ваша активность?\n"
            "низкая: почти не двигаюсь\n"
            "средняя: спорт или долгие прогулки 1–3 раза в неделю\n"
            "высокая: спорт 4 раза в неделю и больше",
            ACTIVITY_BUTTONS,
        )

    if step == "activity":
        if text not in body.ACTIVITY:
            return Answer("Нажмите одну из кнопок.", ACTIVITY_BUTTONS)
        draft["activity"] = text
        draft["step"] = "goal"
        return Answer("Шаг 6 из 6. Ваша цель?", GOAL_BUTTONS)

    # последний шаг: цель
    if text not in body.GOALS:
        return Answer("Нажмите одну из кнопок.", GOAL_BUTTONS)
    draft["goal"] = text
    db.save_profile(conn, user_id, draft)
    drafts.pop(user_id)
    return Answer(profile_text(draft) + "\n\nТеперь пишите, что съели, например «гречка варёная 200».", MAIN_BUTTONS)


def profile_text(profile: dict) -> str:
    value = body.bmi(profile["weight"], profile["height"])
    norm = body.daily_norm(profile)
    return (
        f"Ваш ИМТ: {value} ({body.bmi_category(value)}).\n"
        f"Норма на день: {norm['calories']} ккал, белки {norm['protein']} г, "
        f"жиры {norm['fat']} г, углеводы {norm['carbs']} г."
    )


# ---------- дневник еды ----------

def add_food(conn: Connection, user_id: int, profile: dict, text: str) -> Answer:
    """Записывает «гречка 150» в дневник и показывает итоги дня."""
    try:
        name, grams = foods.parse_entry(text)
        kbju = foods.portion(FOODS, name, grams)
    except ValueError as error:
        return Answer(
            f"{error}.\nПишите так: гречка варёная 200\n\n"
            f"Я знаю такие продукты: {', '.join(sorted(FOODS))}",
            MAIN_BUTTONS,
        )
    db.add_entry(conn, user_id, today(), name, grams, kbju)
    text = f"Записал: {name}, {round(grams)} г, {round(kbju['calories'])} ккал.\n\n"
    return Answer(text + summary_text(conn, user_id, profile), MAIN_BUTTONS)


def summary_text(conn: Connection, user_id: int, profile: dict) -> str:
    norm = body.daily_norm(profile)
    eaten = foods.total(db.entries_for_day(conn, user_id, today()))
    left = foods.remaining(norm, eaten)
    names = {"calories": "Калории", "protein": "Белки", "fat": "Жиры", "carbs": "Углеводы"}
    units = {"calories": "ккал", "protein": "г", "fat": "г", "carbs": "г"}

    lines = ["Съедено за сегодня:"]
    for key in foods.NUTRIENTS:
        line = f"{names[key]}: {round(eaten[key])} из {norm[key]} {units[key]}"
        if left[key] >= 0:
            line += f", осталось {round(left[key])}"
        else:
            line += f", перебор {round(-left[key])}"
        lines.append(line)
    return "\n".join(lines)


def day_summary(conn: Connection, user_id: int, profile: dict) -> Answer:
    entries = db.entries_for_day(conn, user_id, today())
    if not entries:
        return Answer("Сегодня ещё ничего не записано. Напишите, например, «банан 120».", MAIN_BUTTONS)
    lines = ["Записи за сегодня:"]
    for entry in entries:
        lines.append(f"- {entry['food']} {round(entry['grams'])} г, {round(entry['calories'])} ккал")
    text = "\n".join(lines) + "\n\n" + summary_text(conn, user_id, profile)
    return Answer(text, MAIN_BUTTONS)


def delete_last(conn: Connection, user_id: int) -> Answer:
    food = db.delete_last_entry(conn, user_id, today())
    if food is None:
        return Answer("За сегодня нечего удалять.", MAIN_BUTTONS)
    return Answer(f"Удалил последнюю запись: {food}.", MAIN_BUTTONS)


# ---------- график и меню ----------

def day_chart(conn: Connection, user_id: int, profile: dict) -> Answer:
    entries = db.entries_for_day(conn, user_id, today())
    if not entries:
        return Answer("Сегодня ещё ничего не записано, график рисовать не из чего.", MAIN_BUTTONS)
    norm = body.daily_norm(profile)
    eaten = foods.total(entries)
    path = Path("data") / f"chart_{user_id}.png"
    make_chart(foods.percents(norm, eaten), path)
    return Answer("Сколько процентов дневной нормы вы уже съели", MAIN_BUTTONS, path)


def day_menu(conn: Connection, user_id: int, profile: dict) -> Answer:
    norm = body.daily_norm(profile)
    eaten = foods.total(db.entries_for_day(conn, user_id, today()))
    calories_left = norm["calories"] - eaten["calories"]
    if calories_left < menu.MIN_CALORIES:
        return Answer("Норма калорий на сегодня уже набрана.", MAIN_BUTTONS)

    lines = [f"Осталось {round(calories_left)} ккал. Можно съесть:"]
    for name, grams in menu.make_menu(FOODS, calories_left):
        kcal = round(FOODS[name]["calories"] * grams / 100)
        lines.append(f"- {name} {grams} г ({kcal} ккал)")
    return Answer("\n".join(lines), MAIN_BUTTONS)
