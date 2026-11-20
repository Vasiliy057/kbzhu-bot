"""Хранилище: профиль с целью, дневник еды и обновление старой базы."""

import sqlite3
from pathlib import Path

import storage.db as db

# КБЖУ порции, которую тесты пишут в дневник.
KBJU = {"calories": 165.0, "protein": 6.8, "fat": 2.0, "carbs": 32.0}


def make_profile(goal: str = "похудеть", calories: float = 2345) -> db.Profile:
    """Профиль, как его сохраняет бот после диалога."""
    return {
        "sex": "м",
        "weight": 74.0,
        "height": 180.0,
        "age": 18,
        "activity": "средняя",
        "goal": goal,
        "calories": calories,
        "protein": 133.2,
        "fat": 66.6,
        "carbs": 380.0,
    }


def test_profile_saved_and_read(conn: sqlite3.Connection) -> None:
    db.save_profile(conn, 1, make_profile())

    saved = db.get_profile(conn, 1)

    assert saved is not None
    assert saved["weight"] == 74.0
    assert saved["goal"] == "похудеть"
    assert saved["calories"] == 2345


def test_profile_missing_returns_none(conn: sqlite3.Connection) -> None:
    assert db.get_profile(conn, 2) is None


def test_profile_is_replaced(conn: sqlite3.Connection) -> None:
    db.save_profile(conn, 1, make_profile())
    db.save_profile(conn, 1, make_profile(goal="набрать", calories=3035))

    saved = db.get_profile(conn, 1)

    assert saved is not None
    assert saved["goal"] == "набрать"


def test_entries_for_day(conn: sqlite3.Connection) -> None:
    db.add_entry(conn, 1, "2026-11-19", "гречка", 150, KBJU)
    db.add_entry(conn, 1, "2026-11-19", "яйцо", 100, KBJU)

    today_entries = db.entries_for_day(conn, 1, "2026-11-19")

    assert [entry["food"] for entry in today_entries] == ["гречка", "яйцо"]
    assert db.entries_for_day(conn, 1, "2026-11-20") == []
    assert db.entries_for_day(conn, 2, "2026-11-19") == []


def test_delete_last_entry(conn: sqlite3.Connection) -> None:
    db.add_entry(conn, 1, "2026-11-19", "гречка", 150, KBJU)
    db.add_entry(conn, 1, "2026-11-19", "яйцо", 100, KBJU)

    assert db.delete_last_entry(conn, 1, "2026-11-19") is True
    assert [entry["food"] for entry in db.entries_for_day(conn, 1, "2026-11-19")] == [
        "гречка"
    ]
    assert db.delete_last_entry(conn, 1, "2026-11-20") is False


def test_goal_column_added_to_old_base(tmp_path: Path) -> None:
    """База, созданная до появления цели, получает колонку goal без потери данных."""
    connection = db.connect(str(tmp_path / "old.db"))
    connection.execute(
        """CREATE TABLE profiles (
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

    db.create_tables(connection)

    columns = [row[1] for row in connection.execute("PRAGMA table_info(profiles)")]
    assert "goal" in columns

    connection.execute(
        """INSERT INTO profiles
           (user_id, sex, weight, height, age, activity, calories, protein, fat, carbs)
           VALUES (1, 'м', 74, 180, 18, 'средняя', 2345, 133.2, 66.6, 380)"""
    )
    connection.commit()

    saved = db.get_profile(connection, 1)
    assert saved is not None
    assert saved["goal"] == "поддерживать"
    connection.close()
