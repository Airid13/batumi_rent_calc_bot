# -*- coding: utf-8 -*-
import asyncio
import os
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, F
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("BOT_TOKEN не найден в файле .env")

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher(storage=MemoryStorage())

# Состояния (ремонт убран)
class RealEstateForm(StatesGroup):
    currency = State()
    property_price = State()
    monthly_rent = State()
    monthly_expenses = State()

# Клавиатуры
main_kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="Рассчитать доходность")]],
    resize_keyboard=True
)
currency_kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="Рубли"), KeyboardButton(text="Доллары")]],
    resize_keyboard=True
)
skip_expenses_kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="Пропустить (расходы = 0)")]],
    resize_keyboard=True
)

@dp.message(F.text == "/start")
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "🏡 Привет! Я помогу рассчитать доходность инвестиций в недвижимость в Батуми.\n"
        "Нажми кнопку 'Рассчитать доходность', чтобы начать.",
        reply_markup=main_kb
    )

@dp.message(F.text == "Рассчитать доходность")
async def start_calculation(message: Message, state: FSMContext):
    await state.set_state(RealEstateForm.currency)
    await message.answer("💱 Выберите валюту для расчёта:", reply_markup=currency_kb)

@dp.message(RealEstateForm.currency, F.text.in_({"Рубли", "Доллары"}))
async def process_currency(message: Message, state: FSMContext):
    currency = message.text
    await state.update_data(currency=currency)
    await state.set_state(RealEstateForm.property_price)
    symbol = "₽" if currency == "Рубли" else "$"
    await message.answer(f"💰 Введите стоимость объекта недвижимости (в {currency.lower()}, например: 1000000 или 50000):", reply_markup=ReplyKeyboardRemove())

@dp.message(RealEstateForm.currency)
async def wrong_currency(message: Message):
    await message.answer("❌ Пожалуйста, выберите валюту, нажав на кнопку: Рубли или Доллары")

@dp.message(RealEstateForm.property_price)
async def process_price(message: Message, state: FSMContext):
    try:
        price = float(message.text.replace(',', '.'))
        if price <= 0:
            raise ValueError
        await state.update_data(property_price=price)
        await state.set_state(RealEstateForm.monthly_rent)
        await message.answer("📈 Введите ежемесячный арендный доход (в той же валюте):")
    except ValueError:
        await message.answer("❌ Ошибка! Введите положительное число, например 5000000")

@dp.message(RealEstateForm.monthly_rent)
async def process_rent(message: Message, state: FSMContext):
    try:
        rent = float(message.text.replace(',', '.'))
        if rent < 0:
            raise ValueError
        await state.update_data(monthly_rent=rent)
        await state.set_state(RealEstateForm.monthly_expenses)
        await message.answer(
            "📉 Введите ежемесячные расходы (налоги, ЖКУ, управление) или нажмите кнопку:",
            reply_markup=skip_expenses_kb
        )
    except ValueError:
        await message.answer("❌ Ошибка! Введите неотрицательное число.")

@dp.message(RealEstateForm.monthly_expenses)
async def process_expenses(message: Message, state: FSMContext):
    if message.text == "Пропустить (расходы = 0)":
        expenses = 0.0
    else:
        try:
            expenses = float(message.text.replace(',', '.'))
            if expenses < 0:
                raise ValueError
        except ValueError:
            await message.answer("❌ Ошибка! Введите неотрицательное число или нажмите 'Пропустить'.")
            return
    await state.update_data(monthly_expenses=expenses)

    data = await state.get_data()
    currency = data['currency']
    symbol = "₽" if currency == "Рубли" else "$"
    price = data['property_price']
    rent = data['monthly_rent']
    exp = expenses

    # Общие инвестиции = стоимость объекта (ремонт уже включён)
    total_invest = price
    annual_rent = rent * 12
    annual_expenses = exp * 12
    noi = annual_rent - annual_expenses
    cash_on_cash = (noi / total_invest) * 100 if total_invest > 0 else 0
    cap_rate = (noi / price) * 100 if price > 0 else 0
    monthly_cash_flow = rent - exp

    result_text = (
        f"🏡 **Анализ инвестиций в Батуми**\n\n"
        f"💰 Стоимость объекта: {price:,.0f} {symbol}\n"
        f"📈 Ежемесячный доход: {rent:,.0f} {symbol}\n"
        f"📉 Ежемесячные расходы: {exp:,.0f} {symbol}\n"
        f"💵 **Ежемесячный денежный поток:** {monthly_cash_flow:,.0f} {symbol}\n\n"
        f"**Ключевые метрики:**\n"
        f"• **Cash-on-Cash (годовая доходность):** {cash_on_cash:.2f}%\n"
        f"• **Ставка капитализации (Cap Rate):** {cap_rate:.2f}%\n"
        f"• **Чистый операционный доход (NOI) в год:** {noi:,.0f} {symbol}\n\n"
        f"Чтобы начать новый расчёт, нажмите /start"
    )
    await message.answer(result_text, parse_mode="Markdown", reply_markup=main_kb)
    await state.clear()

async def main():
    print("Бот запущен...")
    await dp.start_polling(bot, skip_updates=True)

if __name__ == "__main__":
    asyncio.run(main())