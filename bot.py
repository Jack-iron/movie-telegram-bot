import database
import asyncio
import movies_api
import os
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

TOKEN = os.getenv("BOT_TOKEN")
if not TOKEN:
    raise RuntimeError("BOT_TOKEN is not set")

bot = Bot(token=TOKEN)
dp = Dispatcher()

main_kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="➕ Додати фільм")],
        [KeyboardButton(text="📋 Мій список"), KeyboardButton(text="📊 Статистика")],
        [KeyboardButton(text="🗑 Видалити фільм")]
    ],
    resize_keyboard=True
)
class AddFlow(StatesGroup):
    waiting_title = State()

@dp.message(Command("start"))
async def start_handler(message: types.Message):
    await message.answer("Привіт! Я бот для списку переглянутих фільмів 🎬", reply_markup=main_kb)

@dp.message(Command("add"))
async def add_handler(message: types.Message, state: FSMContext):
    text = message.text.replace("/add", "", 1).strip()

    if not text:
        await message.answer("Напиши назву фільму після команди.\nНаприклад:\n/add Interstellar", reply_markup=main_kb)
        return

    movie = movies_api.search_movie(text)

    if not movie:
        await message.answer("Фільм не знайдено 😢", reply_markup=main_kb)
        return

    # сохраняем в state и ждём подтверждение
    await state.update_data(pending_movie=movie)

    overview = (movie.get("overview") or "").strip()
    overview_short = overview[:350] + ("…" if len(overview) > 350 else "") if overview else "Опис відсутній."

    caption = (
        f"🎬 {movie['title']} ({movie.get('year') or '—'})\n\n"
        f"{overview_short}\n\n"
        f"Посилання: {movie['tmdb_url']}"
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Додати", callback_data="confirm_add")],
        [InlineKeyboardButton(text="❌ Скасувати", callback_data="confirm_cancel")]
    ])

    if movie.get("poster_url"):
        await message.answer_photo(photo=movie["poster_url"], caption=caption, reply_markup=kb)
    else:
        await message.answer(caption, reply_markup=kb)

@dp.message(Command("list"))
async def list_handler(message: types.Message):
    movies = database.get_movies(message.from_user.id)

    if not movies:
        await message.answer("Список пуст 🎬", reply_markup=main_kb)
        return

    response = "Переглянуті фільми:\n\n"
    for i, (db_id, title, url) in enumerate(movies, start=1):
        if url:
            response += f"{i}. {title} — {url}\n"
        else:
            response += f"{i}. {title}\n"

    await message.answer(response, reply_markup=main_kb)

@dp.message(lambda m: m.text == "📋 Мій список")
async def list_button(message: types.Message):
    movies = database.get_movies(message.from_user.id)

    if not movies:
        await message.answer("Список пуст 🎬", reply_markup=main_kb)
        return

    response = "Переглянуті фільми:\n\n"

    for i, (db_id, title, url) in enumerate(movies, start=1):
        if url:
            response += f"{i}. {title} — {url}\n"
        else:
            response += f"{i}. {title}\n"

    await message.answer(response, reply_markup=main_kb)

@dp.message(Command("stats"))
async def stats_handler(message: types.Message):
    total, watched = database.get_stats(message.from_user.id)

    if total == 0:
        await message.answer("В тебе поки немає фільмів 😢", reply_markup=main_kb)
        return

    percent = round((watched / total) * 100, 1)

    await message.answer(
        f"Всього фільмів: {total}\n"
        f"Переглянуто: {watched}\n"
        f"Прогрес: {percent}% 📊",
        reply_markup=main_kb
    )


@dp.message(lambda m: m.text == "📊 Статистика")
async def stats_button(message: types.Message):
    total = database.count_movies(message.from_user.id)
    await message.answer(f"Всього переглянутих фільмів: {total} 📊", reply_markup=main_kb)


@dp.message(lambda m: m.text == "➕ Додати фільм")
async def add_button(message: types.Message, state: FSMContext):
    await state.set_state(AddFlow.waiting_title)
    await message.answer("Напиши назву фільму одним повідомленням.\nНаприклад: Interstellar", reply_markup=main_kb)

@dp.message(lambda m: m.text == "🗑 Видалити фільм")
async def delete_button(message: types.Message):
    await message.answer("Щоб видалити: відкрий список, візьми номер і напиши команду:\n/delete 12", reply_markup=main_kb)

    

@dp.message(Command("delete"))
async def delete_handler(message: types.Message):
    try:
        pos = int(message.text.split()[1])
        if pos < 1:
            raise ValueError
    except:
        await message.answer("Напиши номер зі списку. Приклад:\n/delete 2", reply_markup=main_kb)
        return

    ok = database.delete_by_position(message.from_user.id, pos)
    await message.answer("Видалив 🗑" if ok else "Немає такого номера у списку.", reply_markup=main_kb)


@dp.message(Command("menu"))
async def menu_handler(message: types.Message):
    await message.answer("Меню:", reply_markup=main_kb)

@dp.message(AddFlow.waiting_title)
async def add_by_text(message: types.Message, state: FSMContext):
    query = (message.text or "").strip()

    if len(query) < 2:
        await message.answer("Занадто коротко. Спробуй ще раз.", reply_markup=main_kb)
        return

    movie = movies_api.search_movie(query)

    if not movie:
        await state.clear()
        await message.answer("Фільм не знайдено 😢", reply_markup=main_kb)
        return

    # сохраняем выбранный фильм и ждём подтверждение кнопкой
    await state.update_data(pending_movie=movie)

    overview = (movie.get("overview") or "").strip()
    overview_short = overview[:350] + ("…" if len(overview) > 350 else "") if overview else "Опис відсутній."

    caption = (
        f"🎬 {movie['title']} ({movie.get('year') or '—'})\n\n"
        f"{overview_short}\n\n"
        f"Посилання: {movie['tmdb_url']}"
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Додати", callback_data="confirm_add")],
        [InlineKeyboardButton(text="❌ Скасувати", callback_data="confirm_cancel")]
    ])

    if movie.get("poster_url"):
        await message.answer_photo(photo=movie["poster_url"], caption=caption, reply_markup=kb)
    else:
        await message.answer(caption, reply_markup=kb)

    # НЕ clear() здесь — очистка будет после confirm_add/confirm_cancel

@dp.message(AddFlow.waiting_title)
async def add_by_text(message: types.Message, state: FSMContext):
    query = (message.text or "").strip()

    if len(query) < 2:
        await message.answer("Занадто коротко. Спробуй ще раз 🙂", reply_markup=main_kb)
        return

    movie = movies_api.search_movie(query)

    if not movie:
        await state.clear()
        await message.answer("Фільм не знайдено 😢", reply_markup=main_kb)
        return

    # сохраним фильм во временное состояние, чтобы добавить только после подтверждения
    await state.update_data(pending_movie=movie)

    overview = (movie.get("overview") or "").strip()
    overview_short = overview[:350] + ("…" if len(overview) > 350 else "") if overview else "Опис відсутній."

    caption = (
        f"🎬 {movie['title']} ({movie.get('year') or '—'})\n\n"
        f"{overview_short}\n\n"
        f"Посилання: {movie['tmdb_url']}"
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Додати", callback_data="confirm_add")],
        [InlineKeyboardButton(text="❌ Скасувати", callback_data="confirm_cancel")]
    ])

    if movie.get("poster_url"):
        await message.answer_photo(photo=movie["poster_url"], caption=caption, reply_markup=kb)
    else:
        await message.answer(caption, reply_markup=kb)

    # остаёмся в состоянии до подтверждения (не clear)

@dp.callback_query(lambda c: c.data in ["confirm_add", "confirm_cancel"])
async def confirm_add_handler(callback: types.CallbackQuery, state: FSMContext):

    # 1) Отмена
    if callback.data == "confirm_cancel":
        await state.clear()
        await callback.answer("Скасовано")
        try:
            await callback.message.edit_reply_markup(reply_markup=None)
        except:
            pass
        return

    # 2) Достаём фильм из state
    data = await state.get_data()
    movie = data.get("pending_movie")

    if not movie:
        await state.clear()
        await callback.answer("Немає вибраного фільму. Спробуй ще раз.")
        return

    # 3) Пишем в базу (add_movie должен возвращать True/False)
    inserted = database.add_movie(callback.from_user.id, movie)

    # 4) Чистим state
    await state.clear()

    # 5) Ответ пользователю
    if inserted:
        await callback.answer("Додано ✅")
        await callback.message.answer("✅ Фільм додано до списку!", reply_markup=main_kb)
    else:
        await callback.answer("Вже є 🙂")
        await callback.message.answer("🙂 У твоєму списку вже є такий фільм.", reply_markup=main_kb)

    # 6) Убираем inline-кнопки у карточки
    try:
        await callback.message.edit_reply_markup(reply_markup=None)
    except:
        pass

async def main():
    database.init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
