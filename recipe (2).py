import logging
import asyncio
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes
from telegram.error import TimedOut
import pandas as pd

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

def load_recipes(file_path='Кулинарные_рецепты_с_граммовками.xlsx'):
    df = pd.read_excel(file_path, sheet_name=0, header=0)
    df = df.dropna(subset=['Название блюда', 'Категория'])
    return df

RECIPES_DF = load_recipes()
CATEGORIES = sorted(RECIPES_DF['Категория'].dropna().unique())

async def safe_reply(update: Update, text: str, parse_mode=None, reply_markup=None):
    try:
        await update.message.reply_text(text, parse_mode=parse_mode, reply_markup=reply_markup)
    except TimedOut:
        await asyncio.sleep(1)
        try:
            await update.message.reply_text(text, parse_mode=parse_mode, reply_markup=reply_markup)
        except Exception:
            pass

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()
    welcome_text = (
        "🍽️ *Добро пожаловать в Кулинарного Помощника!*\n\n"
        "Я помогу найти рецепт по ингредиентам, которые у вас есть.\n\n"
        "🔹 *Как это работает?*\n"
        "1️⃣ Сначала выберите категорию блюда (например, «Салаты» или «Выпечка»).\n"
        "2️⃣ Затем введите минимум 3 ингредиента через запятую:\n"
        "Пример: *курица, рис, морковь*.\n"
        "3️⃣ Я покажу подходящие рецепты из выбранной категории!\n\n"
        "Готовы? Выберите категорию ниже 👇"
    )
    keyboard = [[cat] for cat in CATEGORIES]
    reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
    await safe_reply(update, welcome_text, parse_mode="Markdown", reply_markup=reply_markup)

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    help_text = (
        "ℹ️ *Доступные команды:*\n\n"
        "/start — начать работу с ботом\n"
        "/help — показать эту справку\n"
        "Просто следуйте инструкциям после /start!"
    )
    await safe_reply(update, help_text, parse_mode="Markdown")

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()

    if text == "🔄 Начать заново":
        await start(update, context)
        return

    if 'category' not in context.user_data:
        if text in CATEGORIES:
            context.user_data['category'] = text
            msg = (
                f"Отлично! Вы выбрали категорию: *{text}*.\n\n"
                "Теперь введите минимум 5 ингредиента через запятую:\n"
                "Пример: *курица, рис, морковь*"
            )
            await safe_reply(update, msg, parse_mode="Markdown", reply_markup=ReplyKeyboardRemove())
        else:
            keyboard = [[cat] for cat in CATEGORIES]
            reply_markup = ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True)
            await safe_reply(update, "Пожалуйста, выберите категорию из списка ниже:", reply_markup=reply_markup)
        return

    ingredients_input = [ing.strip().lower() for ing in text.split(',')]

    if len(ingredients_input) < 5:
        await safe_reply(update, "⚠️ Пожалуйста, введите минимум 5 ингредиентов через запятую.")
        return

    category = context.user_data['category']
    filtered = RECIPES_DF[RECIPES_DF['Категория'] == category]
    scored_matches = []

    for _, row in filtered.iterrows():
        recipe_ings = str(row['Ингредиенты']).lower()
        matched_count = sum(1 for ing in ingredients_input if ing in recipe_ings)
        scored_matches.append((matched_count, row))

    good_matches = [item for item in scored_matches if item[0] >= 5]
    if not good_matches:
        scored_matches.sort(key=lambda x: x[0], reverse=True)
        good_matches = [item for item in scored_matches if item[0] > 0][:5]

    if not good_matches:
        reply_markup = ReplyKeyboardMarkup([["🔄 Начать заново"]], resize_keyboard=True)
        await safe_reply(
            update,
            f"❌ В категории *{category}* не найдено рецептов с указанными ингредиентами.",
            parse_mode="Markdown",
            reply_markup=reply_markup
        )
    else:
        good_matches.sort(key=lambda x: x[0], reverse=True)
        response = "✅ Найдены подходящие рецепты:\n\n"
        for matched_count, row in good_matches[:5]:
            response += f"🔹 *{row['Название блюда']}* (совпадений: {matched_count})\n"
            response += f"⏱ {int(row['Время приготовления (мин)'])} мин | 🔥 {row['Ккал на 100 г']} ккал\n"
            response += f"📝 Ингредиенты: {row['Ингредиенты']}\n"
            response += f"📋 Приготовление:\n{row['Шаги приготовления']}\n\n"
            if len(response) > 3500:
                await safe_reply(update, response, parse_mode="Markdown")
                response = ""
        if response:
            await safe_reply(update, response, parse_mode="Markdown")

        reply_markup = ReplyKeyboardMarkup([["🔄 Начать заново"]], resize_keyboard=True)
        await safe_reply(update, "Хотите попробовать ещё? Нажмите кнопку ниже:", reply_markup=reply_markup)


def main():
    TOKEN = "8264623165:AAE_xh1pqiL2wOCerl5l_jVNqxoLuKj5r9k"
    app = (
        Application.builder()
        .token(TOKEN)
        .read_timeout(30)
        .write_timeout(30)
        .pool_timeout(30)
        .get_updates_read_timeout(45)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(CommandHandler("help", help_command))

    logger.info("✅ Бот запущен и готов к работе!")
    app.run_polling()

if __name__ == '__main__':
    main()