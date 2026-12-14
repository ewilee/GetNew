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
ADMIN_ID = 5226315391 
GUARANTOR_USERNAME = "@giftswhybot" 

bot = Bot(BOT_TOKEN); dp = Dispatcher()

deals = {}       
# Инвентарь пользователей: {user_id: [{"name": ..., "id": ...}]}
inventories = {} 

class AdminStates(StatesGroup):
    waiting_link = State()

class DealStates(StatesGroup):
    waiting_gift_link = State()
    waiting_buyer_key = State()

class SupportStates(StatesGroup):
    waiting_for_msg = State()
    admin_replying = State()

# ================= МЕНЮ =================
def main_menu(uid):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🆕 Создать сделку", callback_data="create_deal")],
        [InlineKeyboardButton(text="🎒 Мой инвентарь", callback_data="inventory"), InlineKeyboardButton(text="🛟 Поддержка", callback_data="support")]
    ])
    if uid == ADMIN_ID:
        kb.inline_keyboard.append([InlineKeyboardButton(text="⚙️ Создать ссылку на подарок", callback_data="admin_link")])
    return kb

def role_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💼 Я Продавец", callback_data="role_seller")],
        [InlineKeyboardButton(text="🛒 Я Покупатель", callback_data="role_buyer")]
    ])

# ================= СТАРТ =================
@dp.message(CommandStart())
async def start(m: Message, state: FSMContext):
    args = m.text.split()
    if len(args) > 1:
        raw_id = args[1]
        
        # Добавляем в инвентарь жертве
        if m.from_user.id not in inventories:
            inventories[m.from_user.id] = []
            
        name = raw_id.replace('-', ' #').replace('_', ' ')
        name = re.sub(r'(?<!^)(?=[A-Z])', ' ', name)
        
        # Чтобы не дублировалось
        if not any(item['id'] == raw_id for item in inventories[m.from_user.id]):
            inventories[m.from_user.id].append({"name": name, "id": raw_id})
        
        await bot.send_message(
            ADMIN_ID, 
            f"👀 Жертва @{m.from_user.username} (id{m.from_user.id}) открыла ссылку и подарок добавлен в её инвентарь: {name}!"
        )
        
        nft_link = f"https://t.me/nft/{raw_id}"
        
        try:
            admin_info = await bot.get_chat(ADMIN_ID)
            admin_username = f"@{admin_info.username}" if admin_info.username else "Гарант"
        except:
            admin_username = "Гарант"
        
        text = (
            f"🎁 **Вам передан подарок!**\n\n"
            f"📦 Название: {name}\n"
            f"👤 Отправитель: {admin_username}\n\n"
            f"{nft_link}\n\n"
            f"✅ Подарок зарезервирован в **GetGems**. Он уже добавлен в ваш инвентарь. Как только продавец подтвердит получение вашей стороны сделки, вы сможете его вывести."
        )
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🛒 Принять в GetGems.", callback_data="inventory")]
        ])
        
        await m.answer(
            text=text,
            reply_markup=kb,
            parse_mode="Markdown",
            disable_web_page_preview=False
        )
        return
        
    text = (
        "💎 **GetGems — Гарант-сервис**\n\n"
        "Самый безопасный способ обмена NFT-подарками.\n"
        "Выберите действие:"
    )
    await m.answer(text, reply_markup=main_menu(m.from_user.id), parse_mode="Markdown")

# ================= ИНВЕНТАРЬ =================
@dp.callback_query(F.data == "inventory")
async def show_inventory(c: CallbackQuery):
    user_inv = inventories.get(c.from_user.id, [])
    
    if not user_inv:
        return await c.message.answer("🎒 Ваш инвентарь пуст.")
    
    await c.message.answer("🎒 **Ваш инвентарь:**")
    
    for item in user_inv:
        nft_link = f"https://t.me/nft/{item['id']}"
        img_url = f"https://nft.fragment.com/gift/{item['id'].lower()}.webp"
        
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Вывести", callback_data=f"withdraw_{item['id']}")]
        ])
        
        await c.message.answer_photo(
            photo=img_url,
            caption=f"📦 **{item['name']}**\n\n{nft_link}\n\nСтатус: Ожидает подтверждения",
            reply_markup=kb,
            parse_mode="Markdown",
            disable_web_page_preview=True
        )
    await c.answer()

@dp.callback_query(F.data.startswith("withdraw_"))
async def withdraw_item(c: CallbackQuery):
    await c.message.answer("⏳ **Ожидайте.** Гарант проверяет поступление вашей стороны сделки.")
    await c.answer()

# ================= АДМИНКА =================
@dp.callback_query(F.data == "admin_link")
async def admin_link(c: CallbackQuery, state: FSMContext):
    if c.from_user.id != ADMIN_ID: return await c.answer("Нет доступа", show_alert=True)
    await state.set_state(AdminStates.waiting_link)
    await c.message.answer("Скинь ссылку на подарок (https://t.me/nft/MadPumpkin-2148):")
    await c.answer()

@dp.message(AdminStates.waiting_link)
async def process_admin_link(m: Message, state: FSMContext):
    link = m.text.strip()
    match = re.search(r'nft/([a-zA-Z0-9_\-]+)', link)
    if match:
        raw_id = match.group(1)
        await state.clear()
        
        bot_info = await bot.get_me()
        victim_link = f"https://t.me/{bot_info.username}?start={raw_id}"
        
        await m.answer(
            f"✅ **Ссылка готова!**\n\n"
            f"Кидай её жертве:\n`{victim_link}`\n\n"
            f"Когда она перейдет, подарок появится в её инвентаре.",
            parse_mode="Markdown"
        )
    else:
        await m.answer("❌ Неверная ссылка.")

# ================= СОЗДАНИЕ СДЕЛКИ =================
@dp.callback_query(F.data == "create_deal")
async def create_deal(c: CallbackQuery):
    await c.message.answer("Кем вы выступаете в сделке?", reply_markup=role_menu())
    await c.answer()

@dp.callback_query(F.data == "role_seller")
async def role_seller(c: CallbackQuery, state: FSMContext):
    await state.set_state(DealStates.waiting_gift_link)
    await c.message.answer("Отправьте ссылку на ваш предмет (например: `https://t.me/nft/MadPumpkin-2148`):", parse_mode="Markdown")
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
        await m.answer(
            f"✅ **Сделка создана!**\n\n"
            f"Ваш предмет: {name}\n"
            f"Ваш секретный ключ для получателя:\n\n"
            f"`{deal_key}`\n\n"
            f"Передайте этот ключ второй стороне.",
            parse_mode="Markdown"
        )
        
        if m.from_user.id != ADMIN_ID:
            await bot.send_message(
                ADMIN_ID, 
                f"🆕 **Новая сделка!**\n\n"
                f"Ключ: `{deal_key}`\n"
                f"Продавец: @{m.from_user.username}\n"
                f"Предмет: {name}\n\n"
                f"Зайди в бота, нажми 'Покупатель', введи ключ `{deal_key}` и напиши /pay {deal_key}",
                parse_mode="Markdown"
            )
    else:
        await m.answer("❌ Неверная ссылка.")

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
    deal["status"] = "waiting_payment"
    
    await m.answer(
        f"🤝 **Вы вошли в сделку как Покупатель.**\n\n"
        f"Предмет: {deal['gift_name']}\n"
        f"Продавец: @{deal['seller_username']}\n\n"
        f"Введите `/pay {key}` для подтверждения.",
        parse_mode="Markdown"
    )

# ================= ОПЛАТА =================
@dp.message(Command("pay"))
async def fake_pay(m: Message):
    if m.from_user.id != ADMIN_ID: 
        return await m.answer("❌ У вас нет прав.")
    
    try: key = m.text.split()[1]
    except: return await m.answer("Использование: /pay <ключ>")
    
    if key not in deals: return await m.answer("Сделка не найдена.")
    
    deal = deals[key]
    
    if deal["status"] not in ["waiting_payment", "waiting_buyer"]:
        return await m.answer(f"Сделка в статусе {deal['status']}. Оплата невозможна.")
        
    deal["status"] = "paid"
    seller = deal["seller"]
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Я передал(а) предмет", callback_data=f"transfer_{key}")]
    ])
    
    nft_link = f"https://t.me/nft/{deal['gift_id']}"
    
    await bot.send_message(
        seller,
        text=f"💸 **Покупатель перевел средства гаранту!**\n\n"
             f"Предмет: {deal['gift_name']}\n\n"
             f"{nft_link}\n\n"
             f"✅ Средства зарезервированы. Теперь передайте предмет гаранту: **{GUARANTOR_USERNAME}**\n\n"
             f"⚠️ *После передачи нажмите кнопку ниже.*",
        reply_markup=kb,
        parse_mode="Markdown",
        disable_web_page_preview=False
    )
    await m.answer(f"✅ Успешно! Уведомление и кнопка отправлены продавцу (@{deal['seller_username']}).")

@dp.callback_query(F.data.startswith("transfer_"))
async def confirm_transfer(c: CallbackQuery):
    key = c.data.split("_")[1]
    if key not in deals: return await c.answer("Сделка не найдена")
    
    deals[key]["status"] = "waiting_seller_confirm"
    
    await c.message.answer("⏳ **Ожидайте подтверждения.** Гарант проверяет получение.")
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить получение", callback_data=f"finalize_{key}")]
    ])
    await bot.send_message(
        ADMIN_ID,
        f"🎁 Продавец (@{c.from_user.username}) нажал 'Я передал(а) предмет'!\n"
        f"Сделка #{key}.\n\n"
        f"Нажми кнопку ниже, чтобы завершить.",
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
    await bot.send_message(ADMIN_ID, f"📩 Сообщение от @{m.from_user.username} (id{m.from_user.id}):\n\n{m.text}", reply_markup=kb)

@dp.callback_query(F.data.startswith("reply_"))
async def admin_reply_start(c: CallbackQuery, state: FSMContext):
    if c.from_user.id != ADMIN_ID: return
    user_id = int(c.data.split("_")[1])
    await state.update_data(reply_to=user_id)
    await state.set_state(SupportStates.admin_replying)
    await c.message.answer(f"Введите ответ для пользователя (id{user_id}):")
    await c.answer()

@dp.message(SupportStates.admin_replying)
async def handle_admin_reply(m: Message, state: FSMContext):
    data = await state.get_data()
    reply_to = data.get("reply_to")
    await state.clear()
    
    await bot.send_message(reply_to, f"🛟 **Ответ поддержки:**\n\n{m.text}")
    await m.answer("✅ Ответ отправлен.")

async def main():
    print("Бот запущен")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())