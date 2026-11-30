"""Таблица продуктов, разбор строки «гречка 150» и подсчёт КБЖУ за день."""

import csv
from pathlib import Path

FOODS_PATH = Path(__file__).parent.parent / "data" / "foods.csv"

NUTRIENTS = ["calories", "protein", "fat", "carbs"]


def normalize(name: str) -> str:
    """«  Куриная  ГРУДКА » -> «куриная грудка», ё заменяем на е."""
    return " ".join(name.lower().replace("ё", "е").split())


def load_foods(path: Path = FOODS_PATH) -> dict[str, dict]:
    """Читает foods.csv в словарь {название: {калории, белки, жиры, углеводы, группа}}.

    Все числа в таблице на 100 г продукта.
    """
    foods = {}
    with open(path, encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            foods[normalize(row["name"])] = {
                "calories": float(row["calories"]),
                "protein": float(row["protein"]),
                "fat": float(row["fat"]),
                "carbs": float(row["carbs"]),
                "group": row["group"],
            }
    return foods


def parse_entry(text: str) -> tuple[str, float]:
    """Достаёт название и граммы: «гречка 150», «150 г гречка», «150г гречка».

    Слово, которое получилось превратить в число, это граммы,
    остальные слова это название. Порядок не важен.
    """
    name_words = []
    numbers = []
    for word in text.split():
        # «150г» и «150гр» тоже считаем числом: убираем буквы г и р в конце
        number_text = word.replace(",", ".").rstrip("гр")
        # число это только цифры и не больше одной точки: «150», «70.5»
        if number_text.replace(".", "", 1).isdigit():
            numbers.append(float(number_text))
        elif word not in ["г", "гр", "грамм", "граммов"]:
            name_words.append(word)

    if len(numbers) == 0:
        raise ValueError("Не нашёл вес, напишите число граммов")
    if len(numbers) > 1:
        raise ValueError("Напишите только одно число, вес в граммах")
    if len(name_words) == 0:
        raise ValueError("Напишите название продукта")
    grams = numbers[0]
    if grams <= 0 or grams > 5000:
        raise ValueError("Вес должен быть больше 0 и не больше 5000 г")
    return normalize(" ".join(name_words)), grams


def portion(foods: dict[str, dict], name: str, grams: float) -> dict[str, float]:
    """КБЖУ порции: значение на 100 г умножаем на grams / 100."""
    if name not in foods:
        raise ValueError(f"Продукта «{name}» нет в таблице")
    result = {}
    for key in NUTRIENTS:
        result[key] = round(foods[name][key] * grams / 100, 1)
    return result


def total(entries: list[dict]) -> dict[str, float]:
    """Складывает КБЖУ всех записей за день."""
    result = {"calories": 0.0, "protein": 0.0, "fat": 0.0, "carbs": 0.0}
    for entry in entries:
        for key in NUTRIENTS:
            result[key] += entry[key]
    for key in NUTRIENTS:
        result[key] = round(result[key], 1)
    return result


def remaining(norm: dict[str, int], eaten: dict[str, float]) -> dict[str, float]:
    """Сколько осталось до нормы. Если число меньше нуля, это перебор."""
    result = {}
    for key in NUTRIENTS:
        result[key] = round(norm[key] - eaten[key], 1)
    return result


def percents(norm: dict[str, int], eaten: dict[str, float]) -> dict[str, int]:
    """Сколько процентов нормы уже съедено (для графика)."""
    result = {}
    for key in NUTRIENTS:
        result[key] = round(eaten[key] / norm[key] * 100)
    return result
