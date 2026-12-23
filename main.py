import os
import asyncio
import logging
import re
from aiohttp import web
from aiogram import Bot, Dispatcher, Router, F
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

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


# === СОСТОЯНИЯ FSM ===
class QuestionState(StatesGroup):
    waiting_for_question = State()


# === КЛАВИАТУРЫ ===

def get_main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="✍️ Задать вопрос")],
            [KeyboardButton(text="ℹ️ Информация"), KeyboardButton(text="📋 Мои вопросы")],
            [KeyboardButton(text="❓ Помощь")]
        ],
        resize_keyboard=True,
        input_field_placeholder="Выберите действие..."
    )


def get_cancel_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Отмена")]],
        resize_keyboard=True
    )


def get_admin_inline(user_id: int, username: str):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💬 Ответить", callback_data=f"reply_{user_id}")],
        [InlineKeyboardButton(text="👤 Профиль", callback_data=f"profile_{user_id}")]
    ])


# === КОМАНДЫ ===

@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "👋 <b>Добро пожаловать!</b>\n\n"
        "Это сервис для приёма вопросов.\n"
        "Нажмите кнопку ниже или используйте команды.\n\n"
        "<b>Доступные команды:</b>\n"
        "/start — главное меню\n"
        "/ask — задать вопрос\n"
        "/info — информация о сервисе\n"
        "/help — справка по командам\n"
        "/my — история ваших вопросов\n"
        "/cancel — отменить текущее действие",
        parse_mode="HTML",
        reply_markup=get_main_keyboard()
    )


@router.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "📖 <b>Справка по командам</b>\n\n"
        "/start — открыть главное меню\n"
        "/ask — начать ввод вопроса\n"
        "/info — узнать о сервисе\n"
        "/my — посмотреть свои вопросы\n"
        "/cancel — отменить ввод\n\n"
        "💡 <i>Совет:</i> Используйте кнопки под сообщением для быстрого доступа.",
        parse_mode="HTML",
        reply_markup=get_main_keyboard()
    )


@router.message(Command("info"))
async def cmd_info(message: Message):
    await message.answer(
        "ℹ️ <b>О сервисе</b>\n\n"
        "Этот бот предназначен для приёма вопросов и обращений.\n\n"
        "• Все сообщения обрабатываются в порядке поступления\n"
        "• Среднее время ответа — до 24 часов\n"
        "• Ваши данные используются только для связи с вами\n\n"
        "Для начала нажмите «✍️ Задать вопрос».",
        parse_mode="HTML",
        reply_markup=get_main_keyboard()
    )


@router.message(Command("my"))
async def cmd_my(message: Message):
    await message.answer(
        "📋 <b>Ваши вопросы</b>\n\n"
        "История обращений хранится у оператора.\n"
        "Для нового вопроса нажмите «✍️ Задать вопрос».",
        parse_mode="HTML",
        reply_markup=get_main_keyboard()
    )


@router.message(Command("ask"))
async def cmd_ask(message: Message, state: FSMContext):
    await state.set_state(QuestionState.waiting_for_question)
    await message.answer(
        "✍️ <b>Введите ваш вопрос</b>\n\n"
        "Пожалуйста, опишите подробно, но по существу.\n"
        "Для отмены нажмите «❌ Отмена» или /cancel",
        parse_mode="HTML",
        reply_markup=get_cancel_keyboard()
    )


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "❌ Действие отменено.",
        reply_markup=get_main_keyboard()
    )


# === ОБРАБОТКА КНОПОК ===

@router.message(F.text == "✍️ Задать вопрос")
async def btn_ask(message: Message, state: FSMContext):
    await state.set_state(QuestionState.waiting_for_question)
    await message.answer(
        "✍️ <b>Введите ваш вопрос</b>\n\n"
        "Пожалуйста, опишите подробно, но по существу.\n"
        "Для отмены нажмите «❌ Отмена»",
        parse_mode="HTML",
        reply_markup=get_cancel_keyboard()
    )


@router.message(F.text == "ℹ️ Информация")
async def btn_info(message: Message):
    await cmd_info(message)


@router.message(F.text == "📋 Мои вопросы")
async def btn_my(message: Message):
    await cmd_my(message)


@router.message(F.text == "❓ Помощь")
async def btn_help(message: Message):
    await cmd_help(message)


@router.message(F.text == "❌ Отмена")
async def btn_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "❌ Ввод отменён.",
        reply_markup=get_main_keyboard()
    )


# === ПРИЁМ ВОПРОСА ===

@router.message(QuestionState.waiting_for_question)
async def process_question(message: Message, state: FSMContext):
    await state.clear()
    
    user = message.from_user
    nick = f"@{user.username}" if user.username else "без ника"
    full_name = user.full_name or "—"

    header = (
        f"📥 <b>НОВЫЙ ВОПРОС</b>\n\n"
        f"👤 Имя: {full_name}\n"
        f"🔗 Ник: {nick}\n"
        f"🆔 ID: <code>{user.id}</code>\n"
        f"📅 Дата: {message.date.strftime('%d.%m.%Y %H:%M')}\n"
        f"{'─' * 32}\n\n"
        f"<b>Текст вопроса:</b>"
    )

    try:
        # Отправляем админу шапку + текст
        await bot.send_message(
            ADMIN_ID, 
            header, 
            parse_mode="HTML",
            reply_markup=get_admin_inline(user.id, nick)
        )
        # Пересылаем само сообщение (если есть фото/документ — тоже придёт)
        await message.forward(chat_id=ADMIN_ID)
        
        await message.answer(
            "✅ <b>Вопрос отправлен!</b>\n\n"
            "Ваше обращение принято в обработку.\n"
            "Ответ поступит в этот чат.\n\n"
            "Среднее время ответа — до 24 часов.",
            parse_mode="HTML",
            reply_markup=get_main_keyboard()
        )
        logging.info(f"Question from {user.id}: {message.text[:50]}...")
        
    except Exception as e:
        logging.error(f"Error sending to admin: {e}")
        await message.answer(
            "⚠️ <b>Ошибка отправки</b>\n\n"
            "Не удалось доставить вопрос. Попробуйте позже.",
            parse_mode="HTML",
            reply_markup=get_main_keyboard()
        )


# === ОТВЕТ АДМИНА (через реплай) ===

@router.message(F.reply_to_message & F.from_user.id == ADMIN_ID)
async def admin_reply(message: Message):
    target_id = None

    # Способ 1: из пересланного сообщения
    if message.reply_to_message.forward_from:
        target_id = message.reply_to_message.forward_from.id
    
    # Способ 2: парсим ID из текста шапки
    if not target_id:
        match = re.search(r'ID:\s*<code>(\d+)</code>', message.reply_to_message.html_text or "")
        if match:
            target_id = int(match.group(1))
    
    # Способ 3: парсим без HTML тегов
    if not target_id:
        match = re.search(r'ID:\s*(\d+)', message.reply_to_message.text or "")
        if match:
            target_id = int(match.group(1))

    if not target_id:
        await message.answer("❌ Не удалось определить получателя. Попробуйте ответить на пересланное сообщение.")
        return

    try:
        await bot.send_message(
            target_id,
            f"💬 <b>Ответ на ваш вопрос:</b>\n\n{message.text}",
            parse_mode="HTML",
            reply_markup=get_main_keyboard()
        )
        await message.answer(f"✅ Ответ отправлен пользователю <code>{target_id}</code>", parse_mode="HTML")
        logging.info(f"Reply sent to {target_id}")
        
    except Exception as e:
        logging.error(f"Reply error: {e}")
        await message.answer(f"❌ Ошибка: {e}")


# === CALLBACK ДЛЯ INLINE КНОПОК АДМИНА ===

@router.callback_query(F.data.startswith("reply_"))
async def callback_reply(callback: types.CallbackQuery):
    user_id = callback.data.split("_")[1]
    await callback.answer(f"Ответьте реплаем на это сообщение для пользователя {user_id}")
    await callback.message.answer(
        f"💬 Напишите ответ для пользователя <code>{user_id}</code> и отправьте его как ответ на это сообщение.",
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("profile_"))
async def callback_profile(callback: types.CallbackQuery):
    user_id = callback.data.split("_")[1]
    await callback.answer()
    await callback.message.answer(
        f"👤 <b>Профиль пользователя</b>\n\n"
        f"ID: <code>{user_id}</code>\n\n"
        f"Для ответа используйте кнопку «💬 Ответить» или реплай.",
        parse_mode="HTML"
    )


# === WEB-СЕРВЕР (чтобы Render не убивал процесс) ===

async def health(request):
    return web.Response(text="OK")


async def on_startup(app):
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