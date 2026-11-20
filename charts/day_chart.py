"""График за день в PNG.

matplotlib импортируется внутри функции: если библиотеки нет,
бот продолжит работать, а не упадёт при запуске.
"""

import os

# Что рисуем: ключ в словаре КБЖУ и подпись над столбиками.
METRICS: list[tuple[str, str]] = [
    ("calories", "Калории, ккал"),
    ("protein", "Белки, г"),
    ("fat", "Жиры, г"),
    ("carbs", "Углеводы, г"),
]


def make_day_chart(
    eaten: dict[str, float],
    targets: dict[str, float],
    path: str,
    title: str = "Сегодня",
) -> str:
    """Нарисовать 4 столбика «съедено / норма» и сохранить PNG."""
    import matplotlib

    matplotlib.use("Agg")  # рисуем в файл, окно не нужно
    import matplotlib.pyplot as plt

    figure, axes_grid = plt.subplots(2, 2, figsize=(7, 5))
    axes = axes_grid.flatten()

    for axis, metric in zip(axes, METRICS):
        key, label = metric
        values = [eaten.get(key, 0), targets.get(key, 0)]
        bars = axis.bar(["съедено", "норма"], values, color=["#4c72b0", "#dd8452"])
        axis.set_title(label)
        axis.bar_label(bars, fmt="%.0f")

    figure.suptitle(title)
    figure.tight_layout()

    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)

    figure.savefig(path, dpi=120)
    plt.close(figure)
    return path
