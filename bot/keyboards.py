"""Кнопки.

Inline-клавиатура — это список рядов, в каждом ряду список кнопок.
У кнопки два поля: text (что видно) и callback_data (что придёт боту).
"""

# Тип клавиатуры: ряды кнопок, у каждой кнопки текст и callback_data.
Keyboard = list[list[dict[str, str]]]


def main_menu() -> Keyboard:
    return [
        [
            {"text": "Профиль", "callback_data": "profile"},
            {"text": "Итоги дня", "callback_data": "today"},
        ],
        [
            {"text": "Добавить еду", "callback_data": "add"},
            {"text": "График", "callback_data": "chart"},
        ],
        [{"text": "Меню на день", "callback_data": "menu"}],
    ]


def sex_menu() -> Keyboard:
    return [
        [
            {"text": "Мужской", "callback_data": "sex:м"},
            {"text": "Женский", "callback_data": "sex:ж"},
        ]
    ]


def activity_menu() -> Keyboard:
    return [
        [{"text": "Низкая (мало движения)", "callback_data": "activity:низкая"}],
        [{"text": "Средняя (умеренная нагрузка)", "callback_data": "activity:средняя"}],
        [{"text": "Высокая (много движения)", "callback_data": "activity:высокая"}],
    ]


def goal_menu() -> Keyboard:
    """Цель: от неё зависит, урезать норму калорий или добавить."""
    return [
        [{"text": "Похудеть", "callback_data": "goal:похудеть"}],
        [{"text": "Удержать вес", "callback_data": "goal:поддерживать"}],
        [{"text": "Набрать вес", "callback_data": "goal:набрать"}],
    ]
