"""Хранилище на SQLite: профили и дневник еды.

База — обычный файл data/app.db. Таблицы создаются при первом запуске,
данные остаются после перезапуска бота.
"""

import os
import sqlite3

DEFAULT_PATH = os.path.join("data", "app.db")


def connect(path=DEFAULT_PATH):
    """Открыть базу. Папку и файл создаст сам, если их ещё нет."""
    folder = os.path.dirname(path)
    if folder and not os.path.exists(folder):
        os.makedirs(folder)

    conn = sqlite3.connect(path)
    # Строку можно будет читать по имени колонки: row["weight"], а не row[2].
    conn.row_factory = sqlite3.Row
    return conn


def create_tables(conn):
    """Создать таблицы, если их нет. Вызывается один раз при старте."""
    with conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS profiles (
                user_id INTEGER PRIMARY KEY,
                sex TEXT NOT NULL,
                weight REAL NOT NULL,
                height REAL NOT NULL,
                age INTEGER NOT NULL,
                activity TEXT NOT NULL,
                calories REAL NOT NULL,
                protein REAL NOT NULL,
                fat REAL NOT NULL,
                carbs REAL NOT NULL
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS food_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                food TEXT NOT NULL,
                grams REAL NOT NULL,
                calories REAL NOT NULL,
                protein REAL NOT NULL,
                fat REAL NOT NULL,
                carbs REAL NOT NULL
            )"""
        )


def save_profile(conn, user_id, profile):
    """Сохранить профиль. Если он уже был — заменить."""
    with conn:
        conn.execute(
            """INSERT OR REPLACE INTO profiles
               (user_id, sex, weight, height, age, activity,
                calories, protein, fat, carbs)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                user_id,
                profile["sex"],
                profile["weight"],
                profile["height"],
                profile["age"],
                profile["activity"],
                profile["calories"],
                profile["protein"],
                profile["fat"],
                profile["carbs"],
            ),
        )


def get_profile(conn, user_id):
    """Профиль пользователя или None, если он ещё не заполнен."""
    row = conn.execute(
        "SELECT * FROM profiles WHERE user_id = ?", (user_id,)
    ).fetchone()
    if row is None:
        return None
    return dict(row)


def add_entry(conn, user_id, date, food, grams, kbju):
    """Добавить запись в дневник еды на указанную дату."""
    with conn:
        conn.execute(
            """INSERT INTO food_log
               (user_id, date, food, grams, calories, protein, fat, carbs)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                user_id,
                date,
                food,
                grams,
                kbju["calories"],
                kbju["protein"],
                kbju["fat"],
                kbju["carbs"],
            ),
        )


def entries_for_day(conn, user_id, date):
    """Все записи дневника за день в том порядке, в котором их добавляли."""
    rows = conn.execute(
        """SELECT * FROM food_log
           WHERE user_id = ? AND date = ?
           ORDER BY id""",
        (user_id, date),
    ).fetchall()
    return [dict(row) for row in rows]


def delete_last_entry(conn, user_id, date):
    """Удалить последнюю запись за день. True — если что-то удалили."""
    row = conn.execute(
        """SELECT id FROM food_log
           WHERE user_id = ? AND date = ?
           ORDER BY id DESC LIMIT 1""",
        (user_id, date),
    ).fetchone()
    if row is None:
        return False

    with conn:
        conn.execute("DELETE FROM food_log WHERE id = ?", (row["id"],))
    return True
