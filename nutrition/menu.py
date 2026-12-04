"""Меню на остаток дня: жадный подбор продуктов по группам."""

# Из каких групп собираем меню и сколько граммов кладём за раз.
# Порядок важен: сначала белок, потом гарнир и так далее.
PORTIONS = {
    "белок": 150,
    "гарнир": 200,
    "овощи": 200,
    "молочное": 200,
    "фрукты": 150,
}

# если калорий осталось меньше, больше ничего не добавляем
MIN_CALORIES = 50

# сколько раз максимум проходим по всем группам
ROUNDS = 3


def best_foods(foods: dict[str, dict], group: str) -> list[str]:
    """Продукты группы, отсортированные по белку на 1 ккал (лучшие первые)."""
    pairs = []
    for name, food in foods.items():
        if food["group"] == group:
            pairs.append((food["protein"] / food["calories"], name))
    # пары сравниваются по первому элементу, поэтому сортировка идёт по белку на 1 ккал
    pairs.sort(reverse=True)
    names = []
    for pair in pairs:
        names.append(pair[1])  # pair[1] это название
    return names


def make_menu(foods: dict[str, dict], calories_left: float) -> list[tuple[str, int]]:
    """Подбирает продукты, пока не закончатся калории.

    На каждом шаге берём лучший продукт группы (жадно) целой порцией.
    Если порция не влезает в остаток, уменьшаем её.
    В первом круге берём самый белковый продукт группы, во втором второй и т. д.,
    чтобы меню не состояло из одного и того же.
    """
    menu = {}
    for round_number in range(ROUNDS):
        for group in PORTIONS:
            if calories_left < MIN_CALORIES:
                break
            names = best_foods(foods, group)
            if len(names) == 0:
                continue
            name = names[round_number % len(names)]
            kcal_per_100 = foods[name]["calories"]
            grams = min(PORTIONS[group], calories_left / kcal_per_100 * 100)
            grams = round(grams)
            menu[name] = menu.get(name, 0) + grams
            calories_left = calories_left - kcal_per_100 * grams / 100
    return list(menu.items())
