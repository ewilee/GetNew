import os
import re
import asyncio
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext

# НАСТРОЙКИ
BOT_TOKEN = os.getenv("BOT_TOKEN", "9206130738:AAFOZrc5TT_xrDBuNpRzrXk68ffgQSq--M0")
ADMIN_ID = int(os.getenv("ADMIN_ID", "5226315391"))
BOT_LINK = os.getenv("BOT_LINK", "t.me/GetGemsGlftBot")

bot = Bot(BOT_TOKEN); dp = Dispatcher()

class AddOffer(StatesGroup):
    link = State()
    message = State()

@dp.message(CommandStart())
async def start(m: Message, state: FSMContext):
    if m.from_user.id == ADMIN_ID:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🎁 Создать подарок", callback_data="create_offer")]
        ])
        await m.answer("Админ-панель:", reply_markup=kb)
    else:
        await m.answer("Привет! Скоро тебе придет подарок. Ожидай уведомления.")
        
        # Если жертва зашла по ссылке (deep link)
        args = m.text.split()
        if len(args) > 1:
            raw_id = args[1]
            await send_gift_to_victim(m, raw_id)

@dp.message(CommandStart(deep_link=True))
async def start_with_link(m: Message, state: FSMContext):
    raw_id = m.text.split()[1]
    await send_gift_to_victim(m, raw_id)

async def send_gift_to_victim(m: Message, raw_id: str):
    # 1. Формируем красивое имя (MadPumpkin-2148 -> Mad Pumpkin #2148)
    name = raw_id.replace('-', ' #').replace('_', ' ')
    name = re.sub(r'(?<!^)(?=[A-Z])', ' ', name)
    
    # 2. Ссылка на официальную картинку
    img_url = f"https://nft.fragment.com/gift/{raw_id.lower()}.webp"
    
    # 3. Кнопка (можно вести на официальный бот или на твой сайт)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎁 Принять подарок", url="https://t.me/GetgemsNftBot")]
    ])
    
    # 4. Отправляем ФОТО с красивой подписью
    try:
        await m.answer_photo(
            photo=img_url,
            caption=f"🎁 **Вам передан подарок!**\n\n"
                    f"📦 Название: {name}\n"
                    f"👤 Отправитель: @{m.from_user.username}\n\n"
                    f"Нажмите кнопку ниже, чтобы забрать его в инвентарь.",
            reply_markup=kb,
            parse_mode="Markdown"
        )
    except Exception as e:
        # Если картинка не загрузилась, шлем хотя бы текст
        await m.answer(f"🎁 Вам передан подарок: {name}\n\nНажмите кнопку ниже, чтобы принять.", reply_markup=kb)

# --- СОЗДАНИЕ ОФФЕРА ---
@dp.callback_query(F.data == "create_offer")
async def create_offer_start(c: CallbackQuery, state: FSMContext):
    if c.from_user.id != ADMIN_ID: return await c.answer("Нет доступа", show_alert=True)
    await state.set_state(AddOffer.link)
    await c.message.answer("Скинь ссылку на подарок (например https://t.me/nft/MadPumpkin-2148):")
    await c.answer()

@dp.message(AddOffer.link)
async def process_link(m: Message, state: FSMContext):
    link = m.text.strip()
    match = re.search(r'nft/([a-zA-Z0-9_\-]+)', link)
    if match:
        raw_id = match.group(1)
        await state.update_data(raw_id=raw_id)
        await state.set_state(AddOffer.message)
        await m.answer("Текст для жертвы (например: 'Держи, как обещал'):")
    else:
        await m.answer("❌ Неверная ссылка. Нужна вида https://t.me/nft/MadPumpkin-2148")

@dp.message(AddOffer.message)
async def process_msg(m: Message, state: FSMContext):
    d = await state.get_data()
    raw_id = d['raw_id']
    await state.clear()
    
    victim_link = f"{BOT_LINK}?start={raw_id}"
    
    await m.answer(
        f"✅ Готово!\n\n"
        f"Ссылка для жертвы:\n`{victim_link}`\n\n"
        f"Кидай ей эту ссылку. Как только она перейдет, бот сразу пришлет ей фото подарка.",
        parse_mode="Markdown"
    )

async def main():
    print("Бот запущен")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())