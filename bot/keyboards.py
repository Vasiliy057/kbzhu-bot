"""Кнопки.

Inline-клавиатура — это список рядов, в каждом ряду список кнопок.
У кнопки два поля: text (что видно) и callback_data (что придёт боту).
"""


def main_menu():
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


def sex_menu():
    return [
        [
            {"text": "Мужской", "callback_data": "sex:м"},
            {"text": "Женский", "callback_data": "sex:ж"},
        ]
    ]


def activity_menu():
    return [
        [{"text": "Низкая (мало движения)", "callback_data": "activity:низкая"}],
        [{"text": "Средняя (3 тренировки в неделю)", "callback_data": "activity:средняя"}],
        [{"text": "Высокая (5 и больше тренировок)", "callback_data": "activity:высокая"}],
    ]
