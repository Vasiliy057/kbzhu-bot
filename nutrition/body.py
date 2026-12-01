"""ИМТ, проверка данных профиля и дневная норма КБЖУ."""

SEXES = ["мужской", "женский"]

# Коэффициенты активности для формулы Миффлина — Сан Жеора
ACTIVITY = {
    "низкая": 1.2,
    "средняя": 1.55,
    "высокая": 1.725,
}

# Поправка под цель. Это наше решение: -15% чтобы худеть, +15% чтобы набирать
GOALS = {
    "похудеть": 0.85,
    "поддерживать": 1.0,
    "набрать": 1.15,
}


def read_number(text: str, low: float, high: float) -> float:
    """Достаёт число из текста и проверяет, что оно от low до high."""
    try:
        number = float(text.replace(",", "."))
    except ValueError:
        raise ValueError(f"Нужно число от {low} до {high}")
    # так, а не number < low or number > high: «nan» не проходит ни одно сравнение
    if not low <= number <= high:
        raise ValueError(f"Нужно число от {low} до {high}")
    return number


def read_weight(text: str) -> float:
    return read_number(text, 20, 300)


def read_height(text: str) -> float:
    return read_number(text, 100, 250)


def read_age(text: str) -> int:
    # формула Миффлина рассчитана на взрослых, поэтому с 14 лет
    return int(read_number(text, 14, 100))


def bmi(weight: float, height: float) -> float:
    """Индекс массы тела: вес в кг делить на рост в метрах в квадрате."""
    height_m = height / 100
    return round(weight / height_m ** 2, 1)


def bmi_category(value: float) -> str:
    """Категория ИМТ по шкале ВОЗ."""
    if value < 18.5:
        return "недостаток веса"
    if value < 25:
        return "норма"
    if value < 30:
        return "избыточный вес"
    return "ожирение"


def basal_calories(sex: str, weight: float, height: float, age: int) -> float:
    """Сколько калорий тратится в покое (формула Миффлина — Сан Жеора)."""
    calories = 10 * weight + 6.25 * height - 5 * age
    if sex == "мужской":
        return calories + 5
    return calories - 161


def daily_norm(profile: dict) -> dict[str, int]:
    """Норма на день: калории и граммы белков, жиров, углеводов.

    Делим калории так: 30% белки, 30% жиры, 40% углеводы.
    В 1 г белка и углеводов 4 ккал, в 1 г жира 9 ккал.
    """
    calories = basal_calories(profile["sex"], profile["weight"], profile["height"], profile["age"])
    calories = calories * ACTIVITY[profile["activity"]] * GOALS[profile["goal"]]
    calories = round(calories)
    return {
        "calories": calories,
        "protein": round(calories * 0.3 / 4),
        "fat": round(calories * 0.3 / 9),
        "carbs": round(calories * 0.4 / 4),
    }
