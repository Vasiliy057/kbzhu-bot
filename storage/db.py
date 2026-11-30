"""База SQLite: профили пользователей и дневник еды."""

import sqlite3
from pathlib import Path

DB_PATH = Path("data") / "bot.db"


def connect(path: str | Path = DB_PATH) -> sqlite3.Connection:
    """Открывает базу (файл создастся сам) и создаёт таблицы, если их нет."""
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row  # чтобы читать row["weight"], а не row[2]
    with conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS profiles (
                user_id INTEGER PRIMARY KEY,
                sex TEXT NOT NULL,
                weight REAL NOT NULL,
                height REAL NOT NULL,
                age INTEGER NOT NULL,
                activity TEXT NOT NULL,
                goal TEXT NOT NULL
            )"""
        )
        conn.execute(
            """CREATE TABLE IF NOT EXISTS diary (
                id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL,
                day TEXT NOT NULL,
                food TEXT NOT NULL,
                grams REAL NOT NULL,
                calories REAL NOT NULL,
                protein REAL NOT NULL,
                fat REAL NOT NULL,
                carbs REAL NOT NULL
            )"""
        )
    return conn


def save_profile(conn: sqlite3.Connection, user_id: int, profile: dict) -> None:
    """Сохраняет профиль. Старый профиль этого пользователя удаляется."""
    with conn:
        conn.execute("DELETE FROM profiles WHERE user_id = ?", (user_id,))
        conn.execute(
            """INSERT INTO profiles (user_id, sex, weight, height, age, activity, goal)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                user_id,
                profile["sex"],
                profile["weight"],
                profile["height"],
                profile["age"],
                profile["activity"],
                profile["goal"],
            ),
        )


def get_profile(conn: sqlite3.Connection, user_id: int) -> dict | None:
    """Профиль пользователя или None, если он ещё не заполнен."""
    row = conn.execute("SELECT * FROM profiles WHERE user_id = ?", (user_id,)).fetchone()
    if row is None:
        return None
    return dict(row)


def add_entry(
    conn: sqlite3.Connection, user_id: int, day: str, food: str, grams: float, kbju: dict
) -> None:
    """Добавляет запись в дневник еды."""
    with conn:
        conn.execute(
            """INSERT INTO diary (user_id, day, food, grams, calories, protein, fat, carbs)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                user_id,
                day,
                food,
                grams,
                kbju["calories"],
                kbju["protein"],
                kbju["fat"],
                kbju["carbs"],
            ),
        )


def entries_for_day(conn: sqlite3.Connection, user_id: int, day: str) -> list[dict]:
    """Все записи пользователя за день в порядке добавления."""
    rows = conn.execute(
        "SELECT * FROM diary WHERE user_id = ? AND day = ? ORDER BY id",
        (user_id, day),
    ).fetchall()
    return [dict(row) for row in rows]


def delete_last_entry(conn: sqlite3.Connection, user_id: int, day: str) -> str | None:
    """Удаляет последнюю запись за день. Возвращает название продукта или None."""
    row = conn.execute(
        "SELECT id, food FROM diary WHERE user_id = ? AND day = ? ORDER BY id DESC LIMIT 1",
        (user_id, day),
    ).fetchone()
    if row is None:
        return None
    with conn:
        conn.execute("DELETE FROM diary WHERE id = ?", (row["id"],))
    return row["food"]
