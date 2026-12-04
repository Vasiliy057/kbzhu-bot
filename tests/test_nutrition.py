from nutrition.body import basal_calories, bmi, bmi_category, daily_norm, read_age, read_weight
from nutrition.foods import load_foods, normalize, parse_entry, percents, portion, remaining, total
from nutrition.menu import best_foods, make_menu


# Три помощника: True, если на неверный ввод функция бросила ValueError.

def weight_is_rejected(text: str) -> bool:
    try:
        read_weight(text)
    except ValueError:
        return True
    return False


def age_is_rejected(text: str) -> bool:
    try:
        read_age(text)
    except ValueError:
        return True
    return False


def entry_is_rejected(text: str) -> bool:
    try:
        parse_entry(text)
    except ValueError:
        return True
    return False


def test_bmi() -> None:
    assert bmi(70, 175) == 22.9


def test_bmi_category() -> None:
    assert bmi_category(18.4) == "недостаток веса"
    assert bmi_category(18.5) == "норма"
    assert bmi_category(25) == "избыточный вес"
    assert bmi_category(30) == "ожирение"


def test_read_numbers() -> None:
    assert read_weight("70") == 70
    assert read_weight("70,5") == 70.5
    assert read_age("19") == 19


def test_read_numbers_bad_input() -> None:
    for text in ["", "абв", "-5", "5", "1000", "nan", "inf"]:
        assert weight_is_rejected(text)
    for text in ["12", "500", "двадцать"]:
        assert age_is_rejected(text)


def test_basal_calories() -> None:
    # 10 * 70 + 6.25 * 175 - 5 * 20 = 1693.75
    assert basal_calories("мужской", 70, 175, 20) == 1698.75
    assert basal_calories("женский", 70, 175, 20) == 1532.75


def test_daily_norm() -> None:
    profile = {"sex": "мужской", "weight": 70, "height": 175, "age": 20,
               "activity": "средняя", "goal": "поддерживать"}
    # 1698.75 * 1.55 = 2633
    assert daily_norm(profile) == {"calories": 2633, "protein": 197, "fat": 88, "carbs": 263}
    profile["goal"] = "похудеть"
    assert daily_norm(profile)["calories"] == 2238


def test_normalize() -> None:
    assert normalize("  Куриная   ГРУДКА ") == "куриная грудка"
    assert normalize("Варёная") == "вареная"


def test_parse_entry() -> None:
    assert parse_entry("гречка 150") == ("гречка", 150)
    assert parse_entry("Куриная грудка 200,5") == ("куриная грудка", 200.5)


def test_parse_entry_any_order() -> None:
    assert parse_entry("150 гречка") == ("гречка", 150)
    assert parse_entry("150 г гречка") == ("гречка", 150)
    assert parse_entry("150гр куриная грудка") == ("куриная грудка", 150)
    assert parse_entry("куриная 200 грудка") == ("куриная грудка", 200)
    # «5%» не число, поэтому остаётся частью названия
    assert parse_entry("200 творог 5%") == ("творог 5%", 200)


def test_parse_entry_bad_input() -> None:
    for text in ["", "гречка", "150", "150 г", "гречка абв", "гречка 0", "гречка -5", "гречка 9999", "гречка 100 200", "гречка nan"]:
        assert entry_is_rejected(text)


def test_portion() -> None:
    foods = load_foods()
    assert portion(foods, "гречка", 50) == {"calories": 156.5, "protein": 6.3, "fat": 1.6, "carbs": 31.1}


def test_portion_unknown_food() -> None:
    try:
        portion(load_foods(), "пицца", 100)
    except ValueError:
        return  # так и должно быть
    assert False, "Ожидали ValueError"


def test_total_remaining_percents() -> None:
    entries = [
        {"calories": 100.0, "protein": 10.0, "fat": 5.0, "carbs": 2.0},
        {"calories": 50.0, "protein": 1.0, "fat": 0.0, "carbs": 10.0},
    ]
    eaten = total(entries)
    assert eaten == {"calories": 150.0, "protein": 11.0, "fat": 5.0, "carbs": 12.0}
    norm = {"calories": 300, "protein": 11, "fat": 10, "carbs": 6}
    assert remaining(norm, eaten) == {"calories": 150.0, "protein": 0.0, "fat": 5.0, "carbs": -6.0}
    assert percents(norm, eaten) == {"calories": 50, "protein": 100, "fat": 50, "carbs": 200}


def test_total_empty_day() -> None:
    assert total([]) == {"calories": 0.0, "protein": 0.0, "fat": 0.0, "carbs": 0.0}


def test_every_food_has_known_group() -> None:
    groups = ["белок", "гарнир", "овощи", "молочное", "фрукты", "крупа сухая", "жиры", "сладкое"]
    for food in load_foods().values():
        assert food["group"] in groups


TEST_FOODS = {
    "курица": {"calories": 100.0, "protein": 20.0, "fat": 2.0, "carbs": 0.0, "group": "белок"},
    "свинина": {"calories": 250.0, "protein": 16.0, "fat": 21.0, "carbs": 0.0, "group": "белок"},
    "рис": {"calories": 100.0, "protein": 2.0, "fat": 0.0, "carbs": 25.0, "group": "гарнир"},
    "масло": {"calories": 900.0, "protein": 0.0, "fat": 100.0, "carbs": 0.0, "group": "жиры"},
}


def test_best_foods_sorted_by_protein() -> None:
    assert best_foods(TEST_FOODS, "белок") == ["курица", "свинина"]
    assert best_foods(TEST_FOODS, "фрукты") == []


def test_make_menu_one_round() -> None:
    # 150 г курицы = 150 ккал, на рис остаётся 100 ккал = 100 г; масла в меню нет
    assert make_menu(TEST_FOODS, 250) == [("курица", 150), ("рис", 100)]


def test_make_menu_second_round_takes_next_food() -> None:
    # круг 1: курица 150 г (150 ккал), рис 200 г (200 ккал); осталось 150 ккал
    # круг 2: свинина, влезает 60 г (150 ккал)
    assert make_menu(TEST_FOODS, 500) == [("курица", 150), ("рис", 200), ("свинина", 60)]


def test_make_menu_nothing_left() -> None:
    assert make_menu(TEST_FOODS, 0) == []
