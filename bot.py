# bot.py
import os
import logging
from dotenv import load_dotenv

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    Message, ReplyKeyboardMarkup, KeyboardButton,
    InlineKeyboardMarkup, InlineKeyboardButton, CallbackQuery,
)
from aiogram.utils.keyboard import InlineKeyboardBuilder

from questions import QUESTIONS, get_question_text
import database as db

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()

PAGE_SIZE = 10

class FillStates(StatesGroup):
    choosing = State()
    entering = State()

class PracticeStates(StatesGroup):
    in_progress = State()

def main_menu_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📝 Заполнить ответы")],
            [KeyboardButton(text="🎓 Практика")],
            [KeyboardButton(text="📊 Статистика")],
        ],
        resize_keyboard=True,
    )

def board_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🏠 В главное меню")]
        ],
        resize_keyboard=True,
    )

def cancel_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="❌ Отмена")]],
        resize_keyboard=True,
    )

def questions_list_kb(user_id: int, page: int = 0) -> InlineKeyboardMarkup:
    answered = set(db.get_answered_questions(user_id))
    nums = list(QUESTIONS.keys())
    start = page * PAGE_SIZE
    chunk = nums[start:start + PAGE_SIZE]

    kb = InlineKeyboardBuilder()
    for n in chunk:
        mark = "✅" if n in answered else "⬜"
        kb.button(text=f"{mark} {n}", callback_data=f"q:{n}")
    kb.adjust(5)

    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="◀️ Назад", callback_data=f"page:{page-1}"))
    if start + PAGE_SIZE < len(nums):
        nav.append(InlineKeyboardButton(text="Вперёд ▶️", callback_data=f"page:{page+1}"))
    if nav:
        kb.row(*nav)
    return kb.as_markup()

def practice_answer_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="⏭ Пропустить"), KeyboardButton(text="🏁 Завершить практику")]],
        resize_keyboard=True,
    )

def self_rate_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Знаю", callback_data="rate:know"),
            InlineKeyboardButton(text="🤔 Частично", callback_data="rate:partial"),
            InlineKeyboardButton(text="❌ Не знаю", callback_data="rate:no"),
        ]
    ])

@dp.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    db.init_db()
    await state.clear()
    n_done = db.count_answered(message.from_user.id)
    await message.answer(
        "👋 Привет! Я бот для подготовки к экзамену по профсеминару.\n\n"
        f"Вопросов в базе: {len(QUESTIONS)}.\n"
        f"У тебя уже заполнено ответов: {n_done}.\n\n"
        "Выбери режим:",
        reply_markup=main_menu_kb(),
    )

@dp.message(F.text == "🏠 В главное меню")
async def go_to_main_menu(message: Message, state: FSMContext):
    await state.clear()
    await cmd_start(message, state)

@dp.message(F.text == "📝 Заполнить ответы")
async def fill_start(message: Message, state: FSMContext):
    await state.set_state(FillStates.choosing)
    await message.answer(
        "Выбери вопрос. ✅ — ответ уже есть, ⬜ — пусто.",
        reply_markup=board_kb(),
    )
    await message.answer(
        "Список вопросов:",
        reply_markup=questions_list_kb(message.from_user.id, 0),
    )

@dp.callback_query(F.data.startswith("page:"))
async def on_page(cb: CallbackQuery, state: FSMContext):
    page = int(cb.data.split(":")[1])
    await cb.message.edit_reply_markup(reply_markup=questions_list_kb(cb.from_user.id, page))
    await cb.answer()

@dp.callback_query(F.data.startswith("q:"))
async def on_question_selected(cb: CallbackQuery, state: FSMContext):
    num = int(cb.data.split(":")[1])
    existing = db.get_answer(cb.from_user.id, num)
    await state.update_data(question=num)
    await state.set_state(FillStates.entering)

    text = get_question_text(num)
    hint = f"\n\n💬 Текущий ответ:\n{existing}" if existing else "\n\n💬 Ответа пока нет."
    
    await cb.message.answer(
        f"📖 {text}{hint}\n\nВведи свой ответ (или нажми ❌ Отмена):",
        reply_markup=cancel_kb(),
    )
    await cb.answer()

@dp.message(FillStates.entering, F.text == "❌ Отмена")
@dp.message(FillStates.entering, Command("cancel"))
async def cancel_entering(message: Message, state: FSMContext):
    await state.set_state(FillStates.choosing)
    await message.answer(
        "Отменено. Выбери вопрос:",
        reply_markup=board_kb(),
    )
    await message.answer(
        "Список вопросов:",
        reply_markup=questions_list_kb(message.from_user.id, 0),
    )

@dp.message(FillStates.entering)
async def on_answer_text(message: Message, state: FSMContext):
    data = await state.get_data()
    num = data.get("question")
    if not num:
        await state.clear()
        await message.answer("Что-то пошло не так. /start", reply_markup=main_menu_kb())
        return

    db.save_answer(message.from_user.id, num, message.text.strip())
    await state.set_state(FillStates.choosing)
    await message.answer(
        f"✅ Ответ на вопрос {num} сохранён!\n\nМожно выбрать следующий.",
        reply_markup=board_kb(),
    )
    await message.answer(
        "Список вопросов:",
        reply_markup=questions_list_kb(message.from_user.id, 0),
    )

@dp.message(F.text == "🎓 Практика")
async def practice_start(message: Message, state: FSMContext):
    nums = db.get_answered_questions(message.from_user.id)
    if not nums:
        await message.answer(
            "Пока нет ни одного заполненного ответа. Сначала заполни ответы в разделе 📝.",
            reply_markup=main_menu_kb(),
        )
        return

    await state.update_data(queue=nums.copy(), idx=0, correct=0, partial=0, wrong=0)
    await state.set_state(PracticeStates.in_progress)
    await message.answer(
        f"🎓 Практика: {len(nums)} вопросов. Поехали!",
        reply_markup=practice_answer_kb(),
    )
    await ask_next_practice(message, state)

async def ask_next_practice(message: Message, state: FSMContext):
    data = await state.get_data()
    queue = data.get("queue", [])
    idx = data.get("idx", 0)
    if idx >= len(queue):
        await finish_practice(message, state)
        return

    num = queue[idx]
    await state.update_data(current=num)
    await message.answer(
        f"❓ Вопрос {num}\n{QUESTIONS[num]}\n\n"
        "Напиши свой ответ (или нажми «Пропустить»):",
    )

@dp.message(PracticeStates.in_progress, F.text == "⏭ Пропустить")
async def skip_practice(message: Message, state: FSMContext):
    data = await state.get_data()
    num = data.get("current")
    if num:
        await show_reference_and_rate(message, state, user_answer=None)
    else:
        await ask_next_practice(message, state)

@dp.message(PracticeStates.in_progress, F.text == "🏁 Завершить практику")
async def stop_practice(message: Message, state: FSMContext):
    await finish_practice(message, state)

@dp.message(PracticeStates.in_progress)
async def practice_answer(message: Message, state: FSMContext):
    data = await state.get_data()
    num = data.get("current")
    if not num:
        await ask_next_practice(message, state)
        return
    await show_reference_and_rate(message, state, user_answer=message.text.strip())

async def show_reference_and_rate(message: Message, state: FSMContext, user_answer):
    data = await state.get_data()
    num = data.get("current")
    ref = db.get_answer(message.from_user.id, num) or "—"
    header = f"📖 Вопрос {num}: {QUESTIONS[num]}\n\n"
    if user_answer:
        header += f"✍️ Твой ответ:\n{user_answer}\n\n"
    header += f"📌 Эталонный ответ:\n{ref}\n\nОцени себя:"
    await message.answer(header, reply_markup=self_rate_kb())

@dp.callback_query(F.data.startswith("rate:"))
async def on_rate(cb: CallbackQuery, state: FSMContext):
    if await state.get_state() != PracticeStates.in_progress.state:
        await cb.answer("Практика уже не активна", show_alert=True)
        return
    kind = cb.data.split(":")[1]
    data = await state.get_data()
    if kind == "know":
        await state.update_data(correct=data.get("correct", 0) + 1)
    elif kind == "partial":
        await state.update_data(partial=data.get("partial", 0) + 1)
    else:
        await state.update_data(wrong=data.get("wrong", 0) + 1)

    await state.update_data(idx=data.get("idx", 0) + 1)
    await cb.message.edit_reply_markup(reply_markup=None)
    await cb.answer()
    await ask_next_practice(cb.message, state)

async def finish_practice(message: Message, state: FSMContext):
    data = await state.get_data()
    total = data.get("idx", 0)
    c = data.get("correct", 0)
    p = data.get("partial", 0)
    w = data.get("wrong", 0)
    await state.clear()
    await message.answer(
        "🏁 Практика завершена!\n\n"
        f"Пройдено вопросов: {total}\n"
        f"✅ Знаю: {c}\n🤔 Частично: {p}\n❌ Не знаю: {w}\n\n",
        reply_markup=main_menu_kb(),
    )

@dp.message(F.text == "📊 Статистика")
async def stats(message: Message):
    total = len(QUESTIONS)
    done = db.count_answered(message.from_user.id)
    await message.answer(
        f"📊 Прогресс:\nЗаполнено ответов: {done} / {total}\nОсталось: {total - done}",
        reply_markup=main_menu_kb(),
    )

async def main():
    db.init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
