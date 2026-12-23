import os
import asyncio
import logging
import re
from aiohttp import web
from aiogram import Bot, Dispatcher, Router, F
from aiogram.filters import Command
from aiogram.types import Message

BOT_TOKEN = os.environ.get("BOT_TOKEN")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))
PORT = int(os.environ.get("PORT", "10000"))

if not BOT_TOKEN or not ADMIN_ID:
    raise ValueError("Missing BOT_TOKEN or ADMIN_ID")

logging.basicConfig(level=logging.INFO)
router = Router()
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
dp.include_router(router)


# === ТЕКСТЫ БОТА ===

@router.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "Здравствуйте.\n\n"
        "Вы можете задать свой вопрос прямо здесь.\n"
        "Пожалуйста, формулируйте запрос чётко и по существу.\n"
        "Ответ поступит в этот чат.\n\n"
        "/info — дополнительная информация"
    )


@router.message(Command("info"))
async def cmd_info(message: Message):
    await message.answer(
        "Этот канал предназначен для приёма вопросов.\n"
        "Все обращения обрабатываются в порядке поступления.\n"
        "Среднее время ответа — до 24 часов."
    )


@router.message(F.text)
async def handle_question(message: Message):
    if message.from_user.id == ADMIN_ID:
        return

    user = message.from_user
    nick = f"@{user.username}" if user.username else "—"

    header = (
        f"📥 Новый вопрос\n"
        f"От: {nick}\n"
        f"ID: <code>{user.id}</code>\n"
        f"{'─' * 28}"
    )

    try:
        await bot.send_message(ADMIN_ID, header, parse_mode="HTML")
        await message.forward(chat_id=ADMIN_ID)
        await message.answer(
            "Ваш вопрос принят.\nОжидайте ответ в этом чате."
        )
    except Exception as e:
        logging.error(e)
        await message.answer(
            "Произошла ошибка при обработке обращения.\n"
            "Пожалуйста, попробуйте позже."
        )


@router.message(F.reply_to_message & F.from_user.id == ADMIN_ID)
async def handle_answer(message: Message):
    target_id = None

    if message.reply_to_message.forward_from:
        target_id = message.reply_to_message.forward_from.id
    else:
        match = re.search(r'ID:\s*(\d+)', message.reply_to_message.text or "")
        if match:
            target_id = int(match.group(1))

    if not target_id:
        await message.answer("Не удалось определить адресата.")
        return

    try:
        await bot.send_message(
            target_id,
            f"Ответ на ваш вопрос:\n\n{message.text}"
        )
        await message.answer("Ответ отправлен.")
    except Exception as e:
        logging.error(e)
        await message.answer(f"Ошибка отправки: {e}")


# === WEB-СЕРВЕР (чтобы Render не убивал процесс) ===

async def health(request):
    return web.Response(text="OK")


async def on_startup(app):
    """Запускает polling бота при старте веб-сервера"""
    asyncio.create_task(dp.start_polling(bot))
    logging.info("🤖 Bot polling started")


async def init_app():
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    app.on_startup.append(on_startup)
    return app


if __name__ == "__main__":
    web.run_app(init_app(), host="0.0.0.0", port=PORT)