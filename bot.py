
import os
import re
import json
import urllib.request
import urllib.error
import asyncio

from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

load_dotenv()

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODEL = "openrouter/free"

FIELDS = ("name", "date", "time", "guests", "contact")


SYSTEM_PROMPT = """
Ты — вежливый виртуальный помощник Aroma Cafe.

Адрес: Астана, улица Абая, 25.
Время работы: ежедневно с 09:00 до 22:00.

МЕНЮ:
Капучино — 1200 тг.
Латте — 1400 тг.
Американо — 1000 тг.
Чай — 800 тг.
Чизкейк — 1800 тг.
Круассан — 1000 тг.
Завтрак — 2500 тг.

Правила:
1. Отвечай вежливо и понятно.
2. Не придумывай блюда, цены и услуги.
3. Не подтверждай бронирование самостоятельно.
4. Если информации недостаточно, задай уточняющий вопрос.
5. Если гость задаёт провокационный вопрос, сохраняй спокойствие.
6. Не выдумывай вместимость кафе и наличие свободных столиков.

Формат ответа строго следующий:

<размышление>
Кратко укажи, что нужно проверить и какие правила применить.
Не показывай подробную цепочку внутренних рассуждений.
</размышление>

<ответ>
Напиши готовый ответ гостю.
</ответ>

Гостю можно отправлять только содержимое тега <ответ>.
"""



def ask_openrouter(question):
    if not OPENROUTER_API_KEY:
        raise ValueError("Не найден OPENROUTER_API_KEY в .env")

    payload = {
        "model": OPENROUTER_MODEL,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": question}
        ],
        "temperature": 0.3,
        "max_tokens": 3000
    }

    request = urllib.request.Request(
        OPENROUTER_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {OPENROUTER_API_KEY}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com",
            "X-Title": "Aroma Cafe Telegram Bot"
        },
        method="POST"
    )

    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            result = json.loads(response.read().decode("utf-8"))

        print("ОТВЕТ API:", json.dumps(result, ensure_ascii=False, indent=2))

        choices = result.get("choices")
        if not choices:
            raise ValueError("OpenRouter не вернул список choices.")

        message_data = choices[0].get("message", {})
        content = message_data.get("content")

        if isinstance(content, list):
            content = "".join(
                item.get("text", "")
                for item in content
                if isinstance(item, dict)
            )

        if not isinstance(content, str) or not content.strip():
            raise ValueError("Модель не вернула текстовый ответ.")

        return content

    except urllib.error.HTTPError as error:
        details = error.read().decode("utf-8", errors="replace")
        print("ОШИБКА HTTP OPENROUTER:", details)
        raise

        
  


def extract_booking_data(message_text, known_data):
    text = message_text.strip()
    lower = text.lower()
    data = dict(known_data)

    # Имя
    name = re.search(
        r"(?:меня зовут|моё имя|мое имя|имя)\s+([А-ЯЁA-Z][а-яёa-z-]+)",
        text,
        re.IGNORECASE
    )
    if name:
        data["name"] = name.group(1)

    # Дата
    date = re.search(
        r"\b\d{1,2}\s+(?:января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)\b",
        lower
    )
    if date:
        data["date"] = date.group(0)

    # Время
    time = re.search(
        r"\b(?:в\s*)?([01]?\d|2[0-3])[:.](\d{2})\b",
        lower
    )
    if time:
        data["time"] = f"{int(time.group(1)):02d}:{time.group(2)}"

    # Количество гостей
    guests = re.search(
        r"(?:нас будет|будет|нас|гостей)\s*(\d+)",
        lower
    )
    if guests:
        data["guests"] = int(guests.group(1))

    # Телефон
    phone = re.search(r"\+?\d[\d\s()\-]{8,}\d", text)
    if phone:
        digits = re.sub(r"\D", "", phone.group())
        if 10 <= len(digits) <= 15:
            data["contact"] = (
                ("+" if phone.group().startswith("+") else "") + digits
            )

    return json.loads(json.dumps(data, ensure_ascii=False))


def validate_booking_data(data):
    questions = {
        "name": "Как вас зовут?",
        "date": "На какую дату хотите забронировать столик?",
        "time": "На какое время? Мы работаем с 09:00 до 22:00.",
        "guests": "Сколько будет гостей?",
        "contact": "Оставьте, пожалуйста, номер телефона.",
    }

    name = data.get("name")
    if name:
        name = str(name).strip()
        data["name"] = (
            name if len(name) >= 2
            and not any(c.isdigit() for c in name)
            else None
        )

    time = data.get("time")
    if time:
        match = re.fullmatch(r"(\d{1,2}):(\d{2})", str(time))
        if match:
            hour = int(match.group(1))
            minute = int(match.group(2))

            if (
                9 <= hour <= 22
                and minute <= 59
                and not (hour == 22 and minute > 0)
            ):
                data["time"] = f"{hour:02d}:{minute:02d}"
            else:
                data["time"] = None
        else:
            data["time"] = None

    guests = data.get("guests")
    if guests is not None:
        try:
            data["guests"] = (
                int(guests) if int(guests) > 0 else None
            )
        except (TypeError, ValueError):
            data["guests"] = None

    contact = data.get("contact")
    if contact:
        digits = re.sub(r"\D", "", str(contact))
        data["contact"] = (
            ("+" if str(contact).startswith("+") else "") + digits
            if 10 <= len(digits) <= 15
            else None
        )

    for field in FIELDS:
        if not data.get(field):
            return data, questions[field]

    return data, None


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        "Здравствуйте! Добро пожаловать в Aroma Cafe!\n\n"
        "Я помогу узнать меню и оставить заявку на бронирование.\n\n"
        "/menu — наше меню\n"
        "/info — адрес и время работы\n"
        "/booking — забронировать столик\n"
        "/cancel — отменить заявку"
    )


async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🍽 МЕНЮ AROMA CAFE\n\n"
        "☕ Капучино — 1200 тг\n"
        "☕ Латте — 1400 тг\n"
        "☕ Американо — 1000 тг\n"
        "🍵 Чай — 800 тг\n"
        "🍰 Чизкейк — 1800 тг\n"
        "🥐 Круассан — 1000 тг\n"
        "🍳 Завтрак — 2500 тг"
    )


async def info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📍 Aroma Cafe\n"
        "Адрес: Астана, улица Абая, 25\n"
        "Время работы: ежедневно с 09:00 до 22:00."
    )


async def booking(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    context.user_data["booking_data"] = {
        "name": None,
        "date": None,
        "time": None,
        "guests": None,
        "contact": None,
    }

    context.user_data["booking_active"] = True

    await update.message.reply_text(
        "🍽 Бронирование столика в Aroma Cafe!\n\n"
        "Напишите данные одним сообщением: имя, дату, время, "
        "количество гостей и телефон.\n\n"
        "Например: «Меня зовут Анна, хочу прийти 15 декабря "
        "в 18:00, нас будет 4 человека, телефон +77001234567».\n"
        "Если каких-то данных не будет, я уточню их."
    )


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        "Заявка отменена. Если захотите забронировать столик, "
        "напишите /booking."
    )


async def message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    answer = (update.message.text or "").strip()

    # Если гость не заполняет бронирование — обращаемся к AI
    if not context.user_data.get("booking_active"):
        try:
            result = await asyncio.to_thread(
                ask_openrouter,
                answer
            )
            print("ПОЛНЫЙ ОТВЕТ OPENROUTER:", repr(result))

            reasoning = re.search(
                r"<размышление>(.*?)</размышление>",
                result,
                re.DOTALL
            )

            response = re.search(
                r"<ответ>(.*?)</ответ>",
                result,
                re.DOTALL
            )

            if reasoning:
                print(
                    "РАЗБОР ЗАПРОСА:",
                    reasoning.group(1).strip()
                )

            # Отправляем гостю только содержимое тега <ответ>
            if response:
                guest_answer = response.group(1).strip()
                await update.message.reply_text(guest_answer[:4000])
            else:
                print("Модель не вернула правильный формат ответа.")
                await update.message.reply_text(
                    "Извините, не удалось сформировать ответ. "
                    "Попробуйте задать вопрос ещё раз."
                )

        except Exception as error:
            print("Ошибка OpenRouter:", error)
            await update.message.reply_text(
                "Извините, сейчас не удалось получить ответ. "
                "Попробуйте немного позже."
            )

        return

    # Обработка бронирования
    data = extract_booking_data(
        answer,
        context.user_data["booking_data"]
    )

    # Поддержка коротких ответов на уточняющие вопросы
    missing = next(
        (field for field in FIELDS if not data.get(field)),
        None
    )

    if missing == "name" and re.fullmatch(
        r"[А-ЯЁA-Z][а-яёa-z-]+",
        answer,
        re.IGNORECASE
    ):
        data["name"] = answer

    elif missing == "date" and re.fullmatch(
        r"\d{1,2}\s+(?:января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)",
        answer.lower()
    ):
        data["date"] = answer.lower()

    elif missing == "time":
        match = re.fullmatch(
            r"(\d{1,2})(?::(\d{2}))?",
            answer
        )
        if match:
            data["time"] = (
                f"{int(match.group(1)):02d}:"
                f"{match.group(2) or '00'}"
            )

    elif missing == "guests" and re.fullmatch(r"\d+", answer):
        data["guests"] = int(answer)

    elif missing == "contact":
        digits = re.sub(r"\D", "", answer)
        if 10 <= len(digits) <= 15:
            data["contact"] = (
                ("+" if answer.startswith("+") else "") + digits
            )

    data, question = validate_booking_data(data)
    context.user_data["booking_data"] = data

    print(
        "JSON заявки:",
        json.dumps(data, ensure_ascii=False)
    )

    if question:
        await update.message.reply_text(question)
        return

    await update.message.reply_text(
        "✅ Ваша заявка на бронирование принята!\n\n"
        f"Имя: {data['name']}\n"
        f"Дата: {data['date']}\n"
        f"Время: {data['time']}\n"
        f"Количество гостей: {data['guests']}\n"
        f"Телефон: {data['contact']}\n\n"
        "Ожидайте подтверждения от администратора."
    )

    context.user_data.clear()


def main():
    if not TOKEN:
        raise ValueError(
            "Не найден TELEGRAM_BOT_TOKEN в файле .env"
        )

    if not OPENROUTER_API_KEY:
        raise ValueError(
            "Не найден OPENROUTER_API_KEY в файле .env"
        )

    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("menu", menu))
    app.add_handler(CommandHandler("info", info))
    app.add_handler(CommandHandler("booking", booking))
    app.add_handler(CommandHandler("cancel", cancel))

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            message
        )
    )

    print("Aroma Cafe Bot запущен! OpenRouter подключён.")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
