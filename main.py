"""Запуск бота: python main.py

Перед запуском задайте токен в переменной окружения TELEGRAM_BOT_TOKEN.
"""

import os
import time

import requests

from bot import telegram
from bot.handlers import Answer, handle_text
from storage import db


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        print("Не задан токен. Задайте переменную окружения TELEGRAM_BOT_TOKEN (см. README).")
        return

    conn = db.connect()
    offset = 0
    print("Бот запущен. Остановить: Ctrl+C")

    while True:
        try:
            updates = telegram.get_updates(token, offset)
        except requests.RequestException:
            # нет интернета или Telegram недоступен: не падаем, ждём и пробуем снова
            print("Нет связи с Telegram (проверьте интернет и токен). Повтор через 5 секунд.")
            time.sleep(5)
            continue

        for update in updates:
            offset = update["update_id"] + 1
            message = update.get("message")
            if message is None:
                continue

            chat_id = message["chat"]["id"]
            try:
                answer = handle_text(conn, chat_id, message.get("text", ""))
            except Exception as error:
                # неожиданная ошибка в одном сообщении не должна останавливать бота
                print(f"Ошибка при обработке сообщения: {type(error).__name__}: {error}")
                answer = Answer("Что-то пошло не так. Попробуйте ещё раз или нажмите /start.")
            try:
                if answer.photo is None:
                    telegram.send_message(token, chat_id, answer.text, answer.buttons)
                else:
                    telegram.send_photo(token, chat_id, answer.photo, answer.text)
            except requests.HTTPError as error:
                print(f"Telegram не принял ответ: {error}")
            except requests.RequestException as error:
                # текст ошибки не печатаем: в нём адрес запроса вместе с токеном
                print(f"Не получилось отправить ответ, нет связи с Telegram ({type(error).__name__})")


if __name__ == "__main__":
    main()
