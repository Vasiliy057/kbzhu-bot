"""График за день в PNG.

matplotlib импортируется внутри функции: если библиотеки нет,
бот продолжит работать, а не упадёт при запуске.
"""

import os

METRICS = [
    ("calories", "Калории, ккал"),
    ("protein", "Белки, г"),
    ("fat", "Жиры, г"),
    ("carbs", "Углеводы, г"),
]


def make_day_chart(eaten, targets, path, title="Сегодня"):
    """Нарисовать 4 столбика «съедено / норма» и сохранить PNG."""
    import matplotlib

    matplotlib.use("Agg")  # рисуем в файл, окно не нужно
    import matplotlib.pyplot as plt

    figure, axes = plt.subplots(2, 2, figsize=(7, 5))
    axes = axes.flatten()

    for axis, metric in zip(axes, METRICS):
        key = metric[0]
        label = metric[1]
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
