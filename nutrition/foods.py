"""Таблица продуктов, разбор строки «гречка 150» и подсчёт КБЖУ за день."""

# путь от папки проекта: бот и тесты запускаются из неё
FOODS_PATH = "data/foods.csv"

NUTRIENTS = ["calories", "protein", "fat", "carbs"]


def normalize(name: str) -> str:
    """«  Куриная  ГРУДКА » -> «куриная грудка», ё заменяем на е."""
    name = name.lower()
    name = name.replace("ё", "е")
    words = name.split()  # split() без аргументов убирает лишние пробелы
    return " ".join(words)


def load_foods(path: str = FOODS_PATH) -> dict[str, dict]:
    """Читает foods.csv в словарь {название: {калории, белки, жиры, углеводы, группа}}.

    В файле одна строка = один продукт, значения через запятую.
    Все числа в таблице на 100 г продукта.
    """
    file = open(path, encoding="utf-8")
    lines = file.read().splitlines()
    file.close()

    foods = {}
    for line in lines[1:]:  # первая строка это заголовки колонок, её пропускаем
        name, calories, protein, fat, carbs, group = line.split(",")
        foods[normalize(name)] = {
            "calories": float(calories),
            "protein": float(protein),
            "fat": float(fat),
            "carbs": float(carbs),
            "group": group,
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
        # «150г» и «150гр» тоже число: убираем буквы г и р в конце слова
        number_text = word.replace(",", ".").rstrip("гр")
        try:
            numbers.append(float(number_text))
        except ValueError:
            # не число: значит, это часть названия (кроме слов «г», «грамм» и т. п.)
            if word not in ["г", "гр", "грамм", "граммов"]:
                name_words.append(word)

    if len(numbers) == 0:
        raise ValueError("Не нашёл вес, напишите число граммов")
    if len(numbers) > 1:
        raise ValueError("Напишите только одно число, вес в граммах")
    if len(name_words) == 0:
        raise ValueError("Напишите название продукта")
    grams = numbers[0]
    if not 0 < grams <= 5000:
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
            result[key] = result[key] + entry[key]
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
