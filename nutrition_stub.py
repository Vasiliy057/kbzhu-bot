"""ВРЕМЕННЫЕ ЗАГЛУШКИ вместо Васиного пакета nutrition/.

Файл нужен только чтобы бот работал, пока Вася не пришлёт свои формулы.
Когда в проекте появится папка nutrition/ со своими функциями, bot/handlers.py
сам начнёт брать их оттуда, а этот файл можно удалить.

Все значения здесь примерные — настоящие возьмутся из foods.csv.
"""

# КБЖУ на 100 грамм продукта.
FOODS = {
    "гречка": {"calories": 110, "protein": 4.5, "fat": 1.3, "carbs": 21.3},
    "куриная грудка": {"calories": 165, "protein": 31.0, "fat": 3.6, "carbs": 0.0},
    "рис": {"calories": 130, "protein": 2.7, "fat": 0.3, "carbs": 28.0},
    "яйцо": {"calories": 155, "protein": 13.0, "fat": 11.0, "carbs": 1.1},
    "овсянка": {"calories": 88, "protein": 3.0, "fat": 1.7, "carbs": 15.0},
}

# Коэффициенты активности для суточной нормы.
ACTIVITY = {"низкая": 1.2, "средняя": 1.55, "высокая": 1.725}


def food_names():
    """Названия продуктов, которые знает заглушка."""
    return sorted(FOODS.keys())


def targets(profile):
    """Норма КБЖУ на день по формуле Миффлина — Сан Жеора."""
    bmr = 10 * profile["weight"] + 6.25 * profile["height"] - 5 * profile["age"]
    if profile["sex"] == "м":
        bmr = bmr + 5
    else:
        bmr = bmr - 161

    calories = bmr * ACTIVITY[profile["activity"]]
    protein = 1.8 * profile["weight"]
    fat = 0.9 * profile["weight"]
    carbs = (calories - protein * 4 - fat * 9) / 4

    return {
        "calories": round(calories),
        "protein": round(protein, 1),
        "fat": round(fat, 1),
        "carbs": round(carbs, 1),
    }


def parse_food(text):
    """Разобрать строку «гречка 150» в пару (название, граммы)."""
    parts = text.lower().strip().rsplit(" ", 1)
    if len(parts) != 2:
        raise ValueError("нужно название и граммы через пробел")

    name = parts[0].strip()
    try:
        grams = float(parts[1].replace(",", "."))
    except ValueError as error:
        raise ValueError("граммы должны быть числом") from error

    if grams <= 0:
        raise ValueError("граммы должны быть больше нуля")
    if name not in FOODS:
        raise ValueError("такого продукта нет в списке")

    return name, grams


def portion(name, grams):
    """КБЖУ порции: в FOODS значения даны на 100 грамм."""
    food = FOODS[name]
    coefficient = grams / 100
    return {
        "calories": round(food["calories"] * coefficient, 1),
        "protein": round(food["protein"] * coefficient, 1),
        "fat": round(food["fat"] * coefficient, 1),
        "carbs": round(food["carbs"] * coefficient, 1),
    }


def day_totals(entries):
    """Сумма КБЖУ по всем записям дневника за один день."""
    total = {"calories": 0.0, "protein": 0.0, "fat": 0.0, "carbs": 0.0}
    for entry in entries:
        for key in total:
            total[key] = total[key] + entry.get(key, 0)

    result = {}
    for key in total:
        result[key] = round(total[key], 1)
    return result


def menu(profile, eaten):
    """Что ещё можно съесть на остаток калорий."""
    left = profile["calories"] - eaten.get("calories", 0)
    if left <= 0:
        return ["Норма на сегодня закрыта, больше не добавляем."]

    lines = ["Осталось " + str(round(left)) + " ккал."]
    if left > 700:
        lines.append("1) гречка 200 г + куриная грудка 150 г")
        lines.append("2) овсянка 100 г + яйцо 2 шт")
    elif left > 350:
        lines.append("1) рис 150 г + куриная грудка 120 г")
    else:
        lines.append("1) яйцо 2 шт или гречка 100 г")
    return lines
