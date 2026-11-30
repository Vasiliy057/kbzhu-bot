"""Картинка PNG: сколько процентов дневной нормы уже съедено."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # рисуем сразу в файл, окно на экране не нужно
import matplotlib.pyplot as plt


def make_chart(percents: dict[str, int], path: Path) -> None:
    """Рисует 4 столбика (калории, белки, жиры, углеводы) и сохраняет в path."""
    labels = ["Калории", "Белки", "Жиры", "Углеводы"]
    values = [percents["calories"], percents["protein"], percents["fat"], percents["carbs"]]

    fig, ax = plt.subplots(figsize=(7, 4))
    bars = ax.bar(labels, values, color="tab:green")
    ax.bar_label(bars, fmt="%d%%")
    ax.axhline(100, color="red", linestyle="--", label="дневная норма")
    ax.set_ylabel("% от дневной нормы")
    ax.set_title("Съедено за сегодня")
    ax.set_ylim(0, max(values + [100]) * 1.2)
    ax.legend()
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
