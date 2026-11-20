"""Точка входа: long polling и обработка сбоев сети.

Запуск из корня проекта:  python main.py
Токен берётся из переменной окружения BOT_TOKEN или из файла .bot_token.
"""

import os
import time

import storage.db as db
from bot.api import Telegram, TelegramError
from bot.handlers import handle_update


def read_token() -> str:
    """Токен из переменной окружения или из файла .bot_token."""
    token = os.environ.get("BOT_TOKEN", "").strip()
    if token:
        return token
    try:
        with open(".bot_token", "r", encoding="utf-8") as file:
            return file.read().strip()
    except OSError:
        return ""


def main() -> None:
    token = read_token()
    if not token:
        raise SystemExit(
            "Нет токена. Задайте переменную BOT_TOKEN или положите токен в файл .bot_token"
        )

    api = Telegram(token)
    conn = db.connect()
    db.create_tables(conn)

    offset = 0
    print("бот запущен, жду сообщения")
    while True:
        try:
            updates = api.get_updates(offset)
        except TelegramError as error:
            # Сеть отвалилась — не падаем, ждём и пробуем снова.
            print(f"не дозвонился до Telegram: {error}")
            time.sleep(3)
            continue

        for update in updates:
            offset = update["update_id"] + 1
            try:
                handle_update(api, conn, update)
            except TelegramError as error:
                print(f"не смог ответить: {error}")
            except Exception as error:
                # Осознанно: одна ошибка в обработчике не должна останавливать бота.
                print(f"ошибка в обработчике: {error}")


if __name__ == "__main__":
    main()
