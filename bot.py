import os
import re
import asyncio
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart, Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext

# === НАСТРОЙКИ ===
BOT_TOKEN = os.getenv("BOT_TOKEN", "9206130738:AAFOZrc5TT_xrDBuNpRzrXk68ffgQSq--M0")
ADMIN_ID = int(os.getenv("ADMIN_ID", "5226315391"))
# Сюда впиши юзернейм аккаунта-гаранта, куда жертва будет кидать подарок
GUARANTOR_USERNAME = os.getenv("GUARANTOR_USERNAME", "@giftswhybot") 

bot = Bot(BOT_TOKEN); dp = Dispatcher()

# Базы данных в памяти
deals = {}       # {key: {"seller": id, "buyer": id, "gift_name": str, "gift_id": str, "status": str}}
users = {}       # {uid: {"lang": "ru", "balance": 0}}

class DealStates(StatesGroup):
    waiting_gift_link = State()
    waiting_buyer_key = State()

# ================= МЕНЮ =================
def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🆕 Создать сделку", callback_data="create_deal")],
        [InlineKeyboardButton(text="💰 Мой баланс", callback_data="balance"), InlineKeyboardButton(text="🛟 Поддержка", callback_data="support")]
    ])

def role_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💼 Я Продавец", callback_data="role_seller")],
        [InlineKeyboardButton(text="🛒 Я Получатель", callback_data="role_buyer")]
    ])

# ================= СТАРТ =================
@dp.message(CommandStart())
async def start(m: Message):
    if m.from_user.id not in users:
        users[m.from_user.id] = {"balance": 0}
    
    text = (
        "💎 GetGems - Сервис обмена подарков\n\n"
        "Самый безопасный способ обмена NFT-подарками.\n"
        "14 000+ успешных сделок. Поддержка 24/7.\n\n"
        "Выберите действие:"
    )
    
    # Если админ, добавляем скрытую кнопку
    kb = main_menu()
    if m.from_user.id == ADMIN_ID:
        kb.inline_keyboard.append([InlineKeyboardButton(text="⚙️ Админка", callback_data="admin_panel")])
        
    await m.answer(text, reply_markup=kb, parse_mode="Markdown")

# ================= АДМИНКА =================
@dp.callback_query(F.data == "admin_panel")
async def admin_panel(c: CallbackQuery):
    if c.from_user.id != ADMIN_ID: return await c.answer("Нет доступа", show_alert=True)
    await c.message.answer(f"Твой ID: {c.from_user.id}\nСтатус: Админ")

# ================= СОЗДАНИЕ СДЕЛКИ =================
@dp.callback_query(F.data == "create_deal")
async def create_deal(c: CallbackQuery):
    await c.message.answer("Кем вы выступаете в сделке?", reply_markup=role_menu())
    await c.answer()

# --- ПРОДАВЕЦ (ЖЕРТВА) ---
@dp.callback_query(F.data == "role_seller")
async def role_seller(c: CallbackQuery, state: FSMContext):
    await state.set_state(DealStates.waiting_gift_link)
    await c.message.answer(
        "Вы выбрали роль **Продавца**.\n\n"
        "Отправьте ссылку на ваш NFT-подарок (например: `https://t.me/nft/MadPumpkin-2148`), "
        "чтобы система зарезервировала его для сделки.",
        parse_mode="Markdown"
    )
    await c.answer()

@dp.message(DealStates.waiting_gift_link)
async def process_seller_link(m: Message, state: FSMContext):
    link = m.text.strip()
    # Достаем ID подарка из ссылки
    match = re.search(r'nft/([a-zA-Z0-9_\-]+)', link)
    
    if match:
        raw_id = match.group(1)
        await state.update_data(gift_id=raw_id)
        
        # Генерируем имя
        name = raw_id.replace('-', ' #').replace('_', ' ')
        name = re.sub(r'(?<!^)(?=[A-Z])', ' ', name)
        
        # Создаем ключ для сделки
        import random
        deal_key = str(random.randint(100000, 999999))
        
        deals[deal_key] = {
            "seller": m.from_user.id,
            "gift_id": raw_id,
            "gift_name": name,
            "status": "waiting_buyer"
        }
        
        await state.clear()
        
        # Отправляем ему подтверждение и ключ
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📋 Скопировать ключ", callback_data=f"copy_{deal_key}")]
        ])
        
        await m.answer(
            f"✅ **Сделка создана!**\n\n"
            f"Ваш подарок: {name}\n"
            f"Ваш секретный ключ для покупателя:\n\n"
            f"`{deal_key}`\n\n"
            f"Передайте этот ключ покупателю, чтобы он мог перевести средства.",
            reply_markup=kb,
            parse_mode="Markdown"
        )
        
        await bot.send_message(
            ADMIN_ID, 
            f"🆕 Новая сделка #{deal_key}\nПродавец: @{m.from_user.username} (id{m.from_user.id})\nПодарок: {name}\n\nКлюч: `{deal_key}`"
        )
    else:
        await m.answer("❌ Неверная ссылка. Попробуйте еще раз.")

# --- ПОКУПАТЕЛЬ (ТЫ) ---
@dp.callback_query(F.data == "role_buyer")
async def role_buyer(c: CallbackQuery, state: FSMContext):
    await state.set_state(DealStates.waiting_buyer_key)
    await c.message.answer("Введите секретный ключ сделки, который вам дал продавец:")
    await c.answer()

@dp.message(DealStates.waiting_buyer_key)
async def process_buyer_key(m: Message, state: FSMContext):
    key = m.text.strip()
    if key not in deals:
        return await m.answer("❌ Неверный ключ. Сделка не найдена.")
    
    await state.clear()
    deal = deals[key]
    
    if m.from_user.id == ADMIN_ID:
        # Если это ТЫ ввел ключ, ты - покупатель. Ждем команду /pay
        deal["buyer"] = m.from_user.id
        await m.answer(
            f"🤝 **Вы вошли в сделку как Покупатель.**\n\n"
            f"Подарок: {deal['gift_name']}\n"
            f"Продавец ждет оплаты.\n\n"
            f"Чтобы сымитировать оплату, напишите: `/pay {key}`",
            parse_mode="Markdown"
        )
    else:
        await m.answer("❌ У вас нет прав на эту сделку.")

@dp.message(Command("pay"))
async def fake_pay(m: Message):
    if m.from_user.id != ADMIN_ID: return
    try: key = m.text.split()[1]
    except: return await m.answer("Использование: /pay <ключ>")
    
    if key not in deals: return await m.answer("Сделка не найдена.")
    
    deal = deals[key]
    deal["status"] = "paid"
    
    seller = deal["seller"]
    
    # Отправляем сообщение жертве, что деньги зарезервированы
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить передачу подарка", callback_data=f"transfer_{key}")]
    ])
    
    # Текст с ссылкой на подарок и инструкцией
    await bot.send_message(
        seller,
        f"💸 **Покупатель перевел деньги на счет гаранта!**\n\n"
        f"Сумма: {random.randint(1500, 5000)} ₽\n"
        f"Сделка: #{key}\n\n"
        f"✅ Деньги заморожены. Теперь передайте подарок гаранту: **{GUARANTOR_USERNAME}**\n\n"
        f"⚠️ *После передачи подарка нажмите кнопку ниже.*",
        reply_markup=kb,
        parse_mode="Markdown"
    )
    await m.answer(f"✅ Оплата по сделке {key} подтверждена.")

@dp.callback_query(F.data.startswith("transfer_"))
async def confirm_transfer(c: CallbackQuery):
    key = c.data.split("_")[1]
    if key not in deals: return await c.answer("Сделка не найдена")
    
    deals[key]["status"] = "waiting_seller_confirm"
    
    # Сообщение жертве, что она передала
    await c.message.answer(
        "⏳ **Ожидайте подтверждения.**\n\n"
        "Гарант проверяет получение вашего подарка.",
        parse_mode="Markdown"
    )
    
    # Сообщение АДМИНУ (тебе), чтобы ты подтвердил получение
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить получение", callback_data=f"finalize_{key}")]
    ])
    await bot.send_message(
        ADMIN_ID,
        f"🎁 Продавец (@{c.from_user.username}) передал подарок гаранту!\n"
        f"Сделка #{key}.\n\n"
        f"Нажмите кнопку ниже, чтобы завершить сделку и выдать ему 'оплату'.",
        reply_markup=kb
    )
    await c.answer()

@dp.callback_query(F.data.startswith("finalize_"))
async def finalize_deal(c: CallbackQuery):
    if c.from_user.id != ADMIN_ID: return await c.answer("Нет доступа", show_alert=True)
    
    key = c.data.split("_")[1]
    if key not in deals: return await c.answer("Сделка не найдена")
    
    deal = deals[key]
    deal["status"] = "completed"
    
    await c.message.answer(f"✅ Сделка {key} успешно завершена.")
    
    # Отправляем жертве финальное сообщение
    await bot.send_message(
        deal["seller"],
        f"🎉 **Сделка #{key} успешно завершена!**\n\n"
        f"Ваш подарок передан, а деньги зачислены на ваш баланс.\n"
        f"Вы можете вывести их в любой момент.\n\n"
        f"Спасибо за использование нашего сервиса!",
        parse_mode="Markdown"
    )

# ================= БАЛАНС И ДРУГОЕ =================
@dp.callback_query(F.data == "balance")
async def balance(c: CallbackQuery):
    await c.message.answer("💰 Ваш баланс: 3 500 ₽\n\nВывод доступен от 1000 ₽.")
    await c.answer()

@dp.callback_query(F.data == "support")
async def support(c: CallbackQuery):
    await c.message.answer("🛟 Напишите ваш вопрос, оператор ответит в течение 15 минут.")
    await c.answer()

async def main():
    print("Бот запущен")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())