import os
import asyncio
import logging
import re
from aiohttp import web
from aiogram import Bot, Dispatcher, Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    Message, 
    CallbackQuery,
    ReplyKeyboardMarkup, 
    KeyboardButton, 
    InlineKeyboardMarkup, 
    InlineKeyboardButton
)

# === НАСТРОЙКИ ===
BOT_TOKEN = os.environ.get("BOT_TOKEN")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "0"))
PORT = int(os.environ.get("PORT", "10000"))
OWNER_NICK = "syphicate"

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
            [KeyboardButton(text="ℹ️ О сервисе"), KeyboardButton(text="👤 Автор")],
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


def get_admin_inline(user_id: int):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💬 Ответить", callback_data=f"reply_{user_id}")],
        [InlineKeyboardButton(text="👤 Инфо", callback_data=f"profile_{user_id}")]
    ])


# === КОМАНДЫ ===

@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        f"👋 <b>Привет! Это личный бот @{OWNER_NICK}</b>\n\n"
        "Здесь вы можете задать мне вопрос напрямую.\n"
        "Я отвечаю лично на каждое обращение.\n\n"
        "<b>Как это работает:</b>\n"
        "1. Нажмите «✍️ Задать вопрос»\n"
        "2. Напишите текст\n"
        "3. Ожидайте ответ в этом чате\n\n"
        "<b>Команды:</b>\n"
        "/start — главное меню\n"
        "/ask — задать вопрос\n"
        "/author — об авторе\n"
        "/help — справка",
        parse_mode="HTML",
        reply_markup=get_main_keyboard()
    )


@router.message(Command("help"))
async def cmd_help(message: Message):
    await message.answer(
        "📖 <b>Справка</b>\n\n"
        "/start — открыть меню\n"
        "/ask — написать вопрос\n"
        "/author — кто создал бота\n"
        "/cancel — отменить ввод\n\n"
        "💡 Используйте кнопки под сообщением.",
        parse_mode="HTML",
        reply_markup=get_main_keyboard()
    )


@router.message(Command("author"))
async def cmd_author(message: Message):
    await message.answer(
        f"👤 <b>Автор бота</b>\n\n"
        f"Этот сервис создан и поддерживается лично мной.\n"
        f"Мой Telegram: @{OWNER_NICK}\n\n"
        f"Все вопросы проходят через меня напрямую.",
        parse_mode="HTML",
        reply_markup=get_main_keyboard()
    )


@router.message(Command("ask"))
async def cmd_ask(message: Message, state: FSMContext):
    await state.set_state(QuestionState.waiting_for_question)
    await message.answer(
        "✍️ <b>Введите ваш вопрос</b>\n\n"
        "Пишите подробно, но по существу.\n"
        "Для отмены: /cancel или кнопка ниже.",
        parse_mode="HTML",
        reply_markup=get_cancel_keyboard()
    )


@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ Действие отменено.", reply_markup=get_main_keyboard())


# === ОБРАБОТКА КНОПОК ===

@router.message(F.text == "✍️ Задать вопрос")
async def btn_ask(message: Message, state: FSMContext):
    await state.set_state(QuestionState.waiting_for_question)
    await message.answer(
        "✍️ <b>Введите ваш вопрос</b>\n\n"
        "Я прочитаю его лично.\n"
        "Для отмены нажмите «❌ Отмена».",
        parse_mode="HTML",
        reply_markup=get_cancel_keyboard()
    )


@router.message(F.text == "ℹ️ О сервисе")
async def btn_info(message: Message):
    await message.answer(
        f"ℹ️ <b>О сервисе</b>\n\n"
        f"Это персональный канал связи с @{OWNER_NICK}.\n\n"
        "• Я читаю все сообщения лично\n"
        "• Отвечаю по мере возможности\n"
        "• Никаких автоответов и ботов-посредников",
        parse_mode="HTML",
        reply_markup=get_main_keyboard()
    )


@router.message(F.text == "👤 Автор")
async def btn_author(message: Message):
    await cmd_author(message)


@router.message(F.text == "❓ Помощь")
async def btn_help(message: Message):
    await cmd_help(message)


@router.message(F.text == "❌ Отмена")
async def btn_cancel(message: Message, state: FSMContext):
    await state.clear()
    await message.answer("❌ Ввод отменён.", reply_markup=get_main_keyboard())


# === ПРИЁМ ВОПРОСА ===

@router.message(QuestionState.waiting_for_question)
async def process_question(message: Message, state: FSMContext):
    await state.clear()
    
    user = message.from_user
    nick = f"@{user.username}" if user.username else "без ника"
    full_name = user.full_name or "—"

    # Формируем сообщение для админа
    header = (
        f"📥 <b>НОВЫЙ ВОПРОС</b>\n\n"
        f"👤 Имя: {full_name}\n"
        f"🔗 Ник: {nick}\n"
        f"🆔 ID: <code>{user.id}</code>\n"
        f"📅 {message.date.strftime('%d.%m.%Y %H:%M')}\n"
        f"{'─' * 32}\n"
    )

    try:
        # 1. Отправляем шапку с кнопками
        await bot.send_message(
            ADMIN_ID, 
            header, 
            parse_mode="HTML",
            reply_markup=get_admin_inline(user.id)
        )
        
        # 2. Пересылаем само сообщение пользователя
        await message.forward(chat_id=ADMIN_ID)
        
        # 3. Подтверждение пользователю
        await message.answer(
            f"✅ <b>Вопрос отправлен @{OWNER_NICK}!</b>\n\n"
            "Я получил ваше сообщение.\n"
            "Ответ поступит сюда, как только я освобожусь.",
            parse_mode="HTML",
            reply_markup=get_main_keyboard()
        )
        logging.info(f"Question from {user.id} ({nick})")
        
    except Exception as e:
        logging.error(f"Error sending to admin: {e}")
        await message.answer(
            "⚠️ <b>Ошибка отправки</b>\n\n"
            "Не удалось доставить сообщение. Попробуйте позже.",
            parse_mode="HTML",
            reply_markup=get_main_keyboard()
        )


# === ОТВЕТ АДМИНА (ИСПРАВЛЕНО) ===

@router.message(F.reply_to_message & F.from_user.id == ADMIN_ID)
async def admin_reply(message: Message):
    target_id = None
    reply_msg = message.reply_to_message
    
    # 1. Пробуем достать из пересылки
    if reply_msg.forward_from:
        target_id = reply_msg.forward_from.id
    
    # 2. Парсим из HTML текста (ищем внутри <code>)
    if not target_id and reply_msg.html_text:
        match = re.search(r'<code>(\d+)</code>', reply_msg.html_text)
        if match:
            target_id = int(match.group(1))
            
    # 3. Парсим из обычного текста (любое число 6-10 цифр)
    if not target_id and reply_msg.text:
        matches = re.findall(r'\b(\d{6,10})\b', reply_msg.text)
        for m in matches:
            if int(m) != ADMIN_ID:
                target_id = int(m)
                break
    
    # 4. Если отвечают на сообщение с inline кнопкой
    if not target_id and reply_msg.reply_markup:
        try:
            for row in reply_msg.reply_markup.inline_keyboard:
                for btn in row:
                    if btn.callback_data and btn.callback_data.startswith("reply_"):
                        target_id = int(btn.callback_data.split("_")[1])
                        break
        except:
            pass

    if not target_id:
        await message.answer(
            "❌ Не удалось определить кому отвечать.\n\n"
            "Попробуйте нажать кнопку «💬 Ответить» под вопросом."
        )
        return

    try:
        await bot.send_message(
            target_id,
            f"💬 <b>Ответ от @{OWNER_NICK}:</b>\n\n{message.text}",
            parse_mode="HTML",
            reply_markup=get_main_keyboard()
        )
        await message.answer(f"✅ Ответ отправлен.", parse_mode="HTML")
        
    except Exception as e:
        logging.error(f"Reply error: {e}")
        await message.answer(f"❌ Ошибка: {e}")


# === CALLBACK КНОПКИ ===

@router.callback_query(F.data.startswith("reply_"))
async def callback_reply(callback: CallbackQuery):
    user_id = callback.data.split("_")[1]
    await callback.answer()
    await callback.message.answer(
        f"👇 <b>Напишите ответ ниже</b>\n\n"
        f"Просто отправьте сообщение в этот чат, я перешлю его пользователю <code>{user_id}</code>.",
        parse_mode="HTML"
    )
    # Сохраняем ID в состояние, чтобы следующее сообщение админа ушло этому юзеру
    # Но так как у нас простая логика, просто просим реплай или используем последнее сообщение
    # Для простоты: пусть админ пишет "ответ ID текст" или просто реплаем на это сообщение
    
    # Улучшение: если админ отвечает на ЭТО сообщение (с кнопкой), мы тоже можем поймать ID
    # Но текущая логика admin_reply уже умеет парсить callback_data из reply_markup!
    # Так что если админ ответит на сообщение С КНОПКОЙ, код выше (пункт 4) сработает.


@router.callback_query(F.data.startswith("profile_"))
async def callback_profile(callback: CallbackQuery):
    user_id = callback.data.split("_")[1]
    await callback.answer()
    await callback.message.answer(
        f"👤 <b>ID пользователя:</b> <code>{user_id}</code>",
        parse_mode="HTML"
    )


# === WEB-СЕРВЕР (для Render) ===

async def health(request):
    return web.Response(text="OK")


async def on_startup(app):
    asyncio.create_task(dp.start_polling(bot))
    logging.info("🤖 Bot started successfully")


async def init_app():
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_get("/health", health)
    app.on_startup.append(on_startup)
    return app


if __name__ == "__main__":
    web.run_app(init_app(), host="0.0.0.0", port=PORT)