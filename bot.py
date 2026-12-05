import os
import re
import asyncio
import random
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart, Command
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext

# === НАСТРОЙКИ ===
BOT_TOKEN = os.getenv("BOT_TOKEN", "9206130738:AAFOZrc5TT_xrDBuNpRzrXk68ffgQSq--M0")
ADMIN_ID = 5226315391  # Твой ID жестко зашит
GUARANTOR_USERNAME = "@giftswhybot" # Сюда жертва кидает подарок
BOT_LINK = "t.me/GetGemsGlftBot"

bot = Bot(BOT_TOKEN); dp = Dispatcher()

deals = {}       
users = {}       

class DealStates(StatesGroup):
    waiting_gift_link = State()
    waiting_buyer_key = State()

class SupportStates(StatesGroup):
    waiting_for_msg = State()
    admin_replying = State()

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
async def start(m: Message, state: FSMContext):
    if m.from_user.id not in users:
        users[m.from_user.id] = {"balance": 0}
    
    # Если перешли по Deep Link (ссылка с подарком)
    args = m.text.split()
    if len(args) > 1:
        raw_id = args[1]
        # Формируем красивое имя
        name = raw_id.replace('-', ' #').replace('_', ' ')
        name = re.sub(r'(?<!^)(?=[A-Z])', ' ', name)
        img_url = f"https://nft.fragment.com/gift/{raw_id.lower()}.webp"
        
        # ТЕКСТ УНИВЕРСАЛЬНЫЙ (подходит и для денег, и для других вещей)
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🛒 Принять в GetGems", callback_data="accept_gift")]
        ])
        
        await m.answer_photo(
            photo=img_url,
            caption=f"🎁 **Вам передан подарок!**\n\n"
                    f"📦 Название: {name}\n"
                    f"👤 Отправитель: @{m.from_user.username}\n\n"
                    f"✅ Подарок зарезервирован у гаранта. "
                    f"Как только продавец подтвердит получение **вашей стороны сделки**, вы сможете вывести этот подарок.",
            reply_markup=kb,
            parse_mode="Markdown"
        )
        return
    
    text = (
        "💎 **WHY OTC — Гарант-сервис**\n\n"
        "Самый безопасный способ обмена подарками, скинами и любыми услугами.\n"
        "Выберите действие:"
    )
    
    kb = main_menu()
    if m.from_user.id == ADMIN_ID:
        kb.inline_keyboard.append([InlineKeyboardButton(text="⚙️ Админка", callback_data="admin_panel")])
        
    await m.answer(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query(F.data == "accept_gift")
async def accept_gift(c: CallbackQuery):
    await c.message.answer("⏳ **Ожидайте.** Гарант проверяет поступление вашей стороны сделки.")
    await c.answer()

# ================= АДМИНКА =================
@dp.callback_query(F.data == "admin_panel")
async def admin_panel(c: CallbackQuery):
    if c.from_user.id != ADMIN_ID: return await c.answer("Нет доступа", show_alert=True)
    await c.message.answer(f"Твой ID: {c.from_user.id}\nСтатус: Админ\n\nЖди уведомления о новых сделках.")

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
        "Отправьте ссылку на ваш подарок/товар (например: `https://t.me/nft/MadPumpkin-2148`):",
        parse_mode="Markdown"
    )
    await c.answer()

@dp.message(DealStates.waiting_gift_link)
async def process_seller_link(m: Message, state: FSMContext):
    link = m.text.strip()
    match = re.search(r'nft/([a-zA-Z0-9_\-]+)', link)
    
    if match:
        raw_id = match.group(1)
        name = raw_id.replace('-', ' #').replace('_', ' ')
        name = re.sub(r'(?<!^)(?=[A-Z])', ' ', name)
        
        deal_key = str(random.randint(100000, 999999))
        
        deals[deal_key] = {
            "seller": m.from_user.id,
            "seller_username": m.from_user.username,
            "gift_id": raw_id,
            "gift_name": name,
            "status": "waiting_buyer"
        }
        
        await state.clear()
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📋 Скопировать ключ", callback_data=f"copy_{deal_key}")]
        ])
        
        await m.answer(
            f"✅ **Сделка создана!**\n\n"
            f"Ваш предмет: {name}\n"
            f"Ваш секретный ключ для получателя:\n\n"
            f"`{deal_key}`\n\n"
            f"Передайте этот ключ второй стороне.",
            reply_markup=kb,
            parse_mode="Markdown"
        )
        
        # Уведомление тебе
        await bot.send_message(
            ADMIN_ID, 
            f"🆕 **Новая сделка!**\n\n"
            f"Ключ: `{deal_key}`\n"
            f"Продавец: @{m.from_user.username} (id{m.from_user.id})\n"
            f"Предмет: {name}\n\n"
            f"Зайди в бота, нажми 'Получатель', введи ключ `{deal_key}` и напиши /pay {deal_key}",
            parse_mode="Markdown"
        )
    else:
        await m.answer("❌ Неверная ссылка. Попробуйте еще раз.")

# --- ПОЛУЧАТЕЛЬ (ТЫ) ---
@dp.callback_query(F.data == "role_buyer")
async def role_buyer(c: CallbackQuery, state: FSMContext):
    await state.set_state(DealStates.waiting_buyer_key)
    await c.message.answer("Введите секретный ключ сделки:")
    await c.answer()

@dp.message(DealStates.waiting_buyer_key)
async def process_buyer_key(m: Message, state: FSMContext):
    key = m.text.strip()
    if key not in deals:
        return await m.answer("❌ Неверный ключ.")
    
    await state.clear()
    deal = deals[key]
    
    deal["buyer"] = m.from_user.id
    deal["buyer_username"] = m.from_user.username
    deal["status"] = "waiting_payment"
    
    await m.answer(
        f"🤝 **Вы вошли в сделку как Получатель.**\n\n"
        f"Предмет: {deal['gift_name']}\n"
        f"Продавец: @{deal['seller_username']}\n\n"
        f"Введите `/pay {key}` для подтверждения готовности.",
        parse_mode="Markdown"
    )

@dp.message(Command("pay"))
async def fake_pay(m: Message):
    if m.from_user.id != ADMIN_ID: return 
    
    try: key = m.text.split()[1]
    except: return await m.answer("Использование: /pay <ключ>")
    
    if key not in deals: return await m.answer("Сделка не найдена.")
    
    deal = deals[key]
    if deal["status"] != "waiting_payment":
        return await m.answer("Сделка уже оплачена.")
        
    deal["status"] = "paid"
    seller = deal["seller"]
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Я передал(а) предмет", callback_data=f"transfer_{key}")]
    ])
    
    img_url = f"https://nft.fragment.com/gift/{deal['gift_id'].lower()}.webp"
    
    # Отправляем жертве уведомление (универсальное)
    await bot.send_photo(
        seller,
        photo=img_url,
        caption=f"💸 **Получатель подтвердил сделку!**\n\n"
                f"Предмет: {deal['gift_name']}\n\n"
                f"✅ Средства/условия зарезервированы гарантом. Теперь передайте предмет гаранту: **{GUARANTOR_USERNAME}**\n\n"
                f"⚠️ *После передачи нажмите кнопку ниже.*",
        reply_markup=kb,
        parse_mode="Markdown"
    )
    await m.answer(f"✅ Оплата по сделке {key} подтверждена. Жертве отправлено уведомление.")

@dp.callback_query(F.data.startswith("transfer_"))
async def confirm_transfer(c: CallbackQuery):
    key = c.data.split("_")[1]
    if key not in deals: return await c.answer("Сделка не найдена")
    
    deals[key]["status"] = "waiting_seller_confirm"
    
    await c.message.answer("⏳ **Ожидайте подтверждения.**\n\nГарант проверяет получение.")
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить получение", callback_data=f"finalize_{key}")]
    ])
    await bot.send_message(
        ADMIN_ID,
        f"🎁 Продавец (@{c.from_user.username}) нажал 'Я передал(а) предмет'!\n"
        f"Сделка #{key}.\n\n"
        f"Нажми кнопку ниже, чтобы завершить сделку.",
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
    
    await c.message.answer(f"✅ Сделка {key} завершена.")
    
    await bot.send_message(
        deal["seller"],
        f"🎉 **Сделка #{key} успешно завершена!**\n\n"
        f"Ваш предмет передан, а ваша сторона сделки получена.\n"
        f"Спасибо за использование нашего сервиса!",
        parse_mode="Markdown"
    )

# ================= ПОДДЕРЖКА =================
@dp.callback_query(F.data == "support")
async def support_start(c: CallbackQuery, state: FSMContext):
    await state.set_state(SupportStates.waiting_for_msg)
    await c.message.answer("Напишите ваш вопрос, оператор ответит в течение 15 минут.")
    await c.answer()

@dp.message(SupportStates.waiting_for_msg)
async def handle_support_msg(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("✅ Ваше сообщение передано оператору.")
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="↩️ Ответить", callback_data=f"reply_{m.from_user.id}")]
    ])
    await bot.send_message(ADMIN_ID, f"📩 Сообщение от @{m.from_user.username}:\n\n{m.text}", reply_markup=kb)

@dp.callback_query(F.data.startswith("reply_"))
async def admin_reply_start(c: CallbackQuery, state: FSMContext):
    if c.from_user.id != ADMIN_ID: return
    user_id = int(c.data.split("_")[1])
    await state.update_data(reply_to=user_id)
    await state.set_state(SupportStates.admin_replying)
    await c.message.answer(f"Введите ответ для @{user_id}:")
    await c.answer()

@dp.message(SupportStates.admin_replying)
async def handle_admin_reply(m: Message, state: FSMContext):
    data = await state.get_data()
    reply_to = data.get("reply_to")
    await state.clear()
    
    await bot.send_message(reply_to, f"🛟 **Ответ поддержки:**\n\n{m.text}")
    await m.answer("✅ Ответ отправлен.")

@dp.callback_query(F.data == "balance")
async def balance(c: CallbackQuery):
    await c.message.answer("💰 Ваш баланс: 3 500 ₽\n\nВывод доступен от 1000 ₽.")
    await c.answer()

async def main():
    print("Бот запущен")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())