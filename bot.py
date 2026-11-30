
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


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    context.user_data["step"] = "name"

    await update.message.reply_text(
        "Здравствуйте! Я SmartAssistant — универсальный помощник.\n\n"
        "Давайте оформим вашу заявку.\n"
        "Как вас зовут?"
    )


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        "Ваша заявка отменена.\n"
        "Если захотите начать заново, напишите /start."
    )


async def message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    step = context.user_data.get("step")

    if not text:
        await update.message.reply_text(
            "Сообщение пустое. Пожалуйста, введите текст."
        )
        return

    if not step:
        await update.message.reply_text(
            "Чтобы оставить заявку, напишите /start."
        )
        return

    if step == "name":
        context.user_data["name"] = text
        context.user_data["step"] = "contact"

        await update.message.reply_text(
            "Спасибо! Теперь оставьте номер телефона "
            "или Telegram для связи."
        )

    elif step == "contact":
        context.user_data["contact"] = text
        context.user_data["step"] = "request"

        await update.message.reply_text(
            "Что именно вам нужно? Опишите вашу заявку."
        )

    elif step == "request":
        context.user_data["request"] = text

        name = context.user_data["name"]
        contact = context.user_data["contact"]
        request = context.user_data["request"]

        await update.message.reply_text(
            "Спасибо! Ваша заявка принята!\n\n"
            f"Имя: {name}\n"
            f"Контакт: {contact}\n"
            f"Запрос: {request}\n\n"
            "Все данные заполнены."
        )

        context.user_data.clear()


def main():
    if not TOKEN:
        raise ValueError("Не найден TELEGRAM_BOT_TOKEN в файле .env")

    app = ApplicationBuilder().token(TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("cancel", cancel))

    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, message)
    )

    print("SmartAssistant запущен!")

    app.run_polling()


if __name__ == "__main__":
    main()
