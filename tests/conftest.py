"""Общая настройка тестов: пути, поддельный Telegram и пустая база.

Запуск из корня проекта:  pytest
"""

import os
import sqlite3
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTS_DIR = os.path.dirname(os.path.abspath(__file__))

# Чтобы тесты видели и пакеты проекта (bot, storage, charts), и helpers.py.
for path in (PROJECT_ROOT, TESTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

import storage.db as db  # noqa: E402  (импорт после правки sys.path)
from helpers import FakeTelegram  # noqa: E402


@pytest.fixture
def api() -> FakeTelegram:
    """Телеграм, который ничего не отправляет, а запоминает."""
    return FakeTelegram()


@pytest.fixture
def conn(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    """Пустая база в отдельной папке: настоящий data/app.db не трогаем."""
    connection = db.connect(str(tmp_path / "test.db"))
    db.create_tables(connection)
    yield connection
    connection.close()
