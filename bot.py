
import os
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)

load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

MENU = (
    "☕ МЕНЮ AROMA CAFE\n\n"
    "Капучино — 1 200 тг.\n"
    "Латте — 1 400 тг.\n"
    "Американо — 1 000 тг.\n"
    "Чай — 800 тг.\n"
    "Чизкейк — 1 800 тг.\n"
    "Круассан — 1 000 тг.\n"
    "Завтрак — 2 500 тг.\n\n"
    "Для бронирования напишите /booking."
)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "Здравствуйте! ❤️ Добро пожаловать в Aroma Cafe!\n\n"
        "Я виртуальный администратор кафе.\n\n"
        "Я могу показать меню, рассказать о кафе "
        "и принять заявку на бронирование столика.\n\n"
        "Команды:\n"
        "/menu — меню и цены\n"
        "/booking — забронировать столик\n"
        "/info — адрес и время работы\n"
        "/cancel — отменить заявку"
    )


async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(MENU)


async def info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📍 Aroma Cafe\n"
        "Адрес: город Астана, улица Абая, 25.\n"
        "Время работы: ежедневно с 09:00 до 22:00.\n\n"
        "Будем рады видеть вас!"
    )


async def booking(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    context.user_data["step"] = "name"
    await update.message.reply_text(
        "🍰 Бронирование столика в Aroma Cafe!\n\n"
        "Как вас зовут?"
    )


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    await update.message.reply_text(
        "Заявка отменена.\n"
        "Чтобы начать заново, напишите /booking."
    )


async def message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    step = context.user_data.get("step")

    if not step:
        await update.message.reply_text(
            "Выберите команду:\n"
            "/menu — меню\n"
            "/booking — бронирование\n"
            "/info — информация о кафе"
        )
        return

    if step == "name":
        context.user_data["name"] = text
        context.user_data["step"] = "date"
        await update.message.reply_text(
            "На какую дату хотите забронировать столик?"
        )

    elif step == "date":
        context.user_data["date"] = text
        context.user_data["step"] = "time"
        await update.message.reply_text(
            "На какое время? Мы работаем с 09:00 до 22:00."
        )

    elif step == "time":
        context.user_data["time"] = text
        context.user_data["step"] = "guests"
        await update.message.reply_text(
            "Сколько гостей будет?"
        )

    elif step == "guests":
        context.user_data["guests"] = text
        context.user_data["step"] = "contact"
        await update.message.reply_text(
            "Оставьте номер телефона для связи."
        )

    elif step == "contact":
        context.user_data["contact"] = text

        name = context.user_data["name"]
        date = context.user_data["date"]
        time = context.user_data["time"]
        guests = context.user_data["guests"]
        contact = context.user_data["contact"]

        await update.message.reply_text(
            "✅ Ваша заявка на бронирование принята!\n\n"
            f"Имя: {name}\n"
            f"Дата: {date}\n"
            f"Время: {time}\n"
            f"Количество гостей: {guests}\n"
            f"Телефон: {contact}\n\n"
            "Заявка ожидает подтверждения администратора. "
            "Спасибо, что выбрали Aroma Cafe! ❤️"
        )

        context.user_data.clear()


def main():
    if not TOKEN:
        raise ValueError("Не найден TELEGRAM_BOT_TOKEN в файле .env")

    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("menu", menu))
    app.add_handler(CommandHandler("info", info))
    app.add_handler(CommandHandler("booking", booking))
    app.add_handler(CommandHandler("cancel", cancel))

    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, message)
    )

    print("Aroma Cafe Bot запущен!")

    app.run_polling()


if __name__ == "__main__":
    main()
