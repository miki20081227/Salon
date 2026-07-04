import asyncio
import logging
import os
from dotenv import load_dotenv
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
import gspread
from oauth2client.service_account import ServiceAccountCredentials

from config import BOT_TOKEN, ADMIN_ID

load_dotenv()
logging.basicConfig(level=logging.INFO)

bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)


class BookingForm(StatesGroup):
    name = State()
    phone = State()
    service = State()
    date = State()
    time = State()


SERVICES = {
    "Стрижка женская": "от 1500 ₽",
    "Стрижка мужская": "от 800 ₽",
    "Окрашивание": "от 3000 ₽",
    "Маникюр": "от 1200 ₽",
    "Педикюр": "от 1800 ₽"
}


def save_to_google_sheets(data):
    """Сохраняет заявку в Google Таблицу"""
    try:
        scope = [
            'https://spreadsheets.google.com/feeds',
            'https://www.googleapis.com/auth/drive'
        ]
        creds = ServiceAccountCredentials.from_json_keyfile_name('credentials.json', scope)
        client = gspread.authorize(creds)
        spreadsheet_id = os.getenv("GOOGLE_SHEETS_ID")
        spreadsheet = client.open_by_key(spreadsheet_id)
        sheet = spreadsheet.sheet1
        sheet.append_row([
            data['date'],
            data['time'],
            data['name'],
            data['phone'],
            data['service'],
            'Новая'
        ])
        print(f"✅ Заявка сохранена в таблицу: {data['name']}")
        return True
    except Exception as e:
        print(f"❌ Ошибка сохранения в таблицу: {e}")
        return False


main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="📋 Услуги"), KeyboardButton(text="📅 Записаться")],
        [KeyboardButton(text="ℹ️ О нас"), KeyboardButton(text="📞 Контакты")]
    ],
    resize_keyboard=True
)


@dp.message(Command("start"))
async def cmd_start(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "✨ Добро пожаловать в салон красоты 'Аврора'!\n\n"
        "Мы рады предложить вам профессиональные услуги по уходу за собой.\n\n"
        "Выберите действие:",
        reply_markup=main_menu
    )


@dp.message(F.text == "📋 Услуги")
async def show_services(message: types.Message):
    services_text = "💇‍♀️ Наши услуги:\n\n"
    for service, price in SERVICES.items():
        services_text += f"• {service} — {price}\n"
    services_text += "\n📅 Для записи нажмите кнопку 'Записаться'"
    await message.answer(services_text)


@dp.message(F.text == "📅 Записаться")
async def start_booking(message: types.Message, state: FSMContext):
    await message.answer("👤 Как вас зовут?")
    await state.set_state(BookingForm.name)


@dp.message(BookingForm.name)
async def process_name(message: types.Message, state: FSMContext):
    await state.update_data(name=message.text)
    await message.answer("📱 Введите ваш номер телефона:")
    await state.set_state(BookingForm.phone)


@dp.message(BookingForm.phone)
async def process_phone(message: types.Message, state: FSMContext):
    await state.update_data(phone=message.text)
    services_kb = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=service)] for service in SERVICES.keys()],
        resize_keyboard=True
    )
    await message.answer("💇‍♀️ Какую услугу хотите?", reply_markup=services_kb)
    await state.set_state(BookingForm.service)


@dp.message(BookingForm.service)
async def process_service(message: types.Message, state: FSMContext):
    if message.text not in SERVICES:
        await message.answer("Пожалуйста, выберите услугу из списка")
        return
    await state.update_data(service=message.text)
    await message.answer("📅 На какую дату хотите записаться? (формат: ДД.ММ.ГГГГ)")
    await state.set_state(BookingForm.date)


@dp.message(BookingForm.date)
async def process_date(message: types.Message, state: FSMContext):
    await state.update_data(date=message.text)
    await message.answer("🕐 На какое время? (например, 14:30)")
    await state.set_state(BookingForm.time)


@dp.message(BookingForm.time)
async def process_time(message: types.Message, state: FSMContext):
    await state.update_data(time=message.text)
    data = await state.get_data()

    booking_text = (
        f"✅ Заявка принята!\n\n"
        f"👤 Имя: {data['name']}\n"
        f"📱 Телефон: {data['phone']}\n"
        f"💇‍♀️ Услуга: {data['service']}\n"
        f"📅 Дата: {data['date']}\n"
        f"🕐 Время: {data['time']}\n\n"
        f"Мы свяжемся с вами для подтверждения!"
    )
    await message.answer(booking_text, reply_markup=main_menu)

    try:
        admin_text = (
            f"🆕 Новая заявка!\n\n"
            f"👤 {data['name']}\n"
            f"📱 {data['phone']}\n"
            f"💇‍♀️ {data['service']}\n"
            f"📅 {data['date']} в {data['time']}"
        )
        await bot.send_message(ADMIN_ID, admin_text)
    except Exception as e:
        print(f"Ошибка отправки админу: {e}")

    save_to_google_sheets(data)
    await state.clear()


@dp.message(F.text == "ℹ️ О нас")
async def about_us(message: types.Message):
    await message.answer(
        "✨ Салон красоты 'Аврора'\n\n"
        "Мы работаем с 2015 года и предлагаем широкий спектр услуг:\n"
        "• Стрижки и укладки\n"
        "• Окрашивание\n"
        "• Маникюр и педикюр\n"
        "• Косметология\n\n"
        "📍 Адрес: ул. Примерная, 123\n"
        "🕐 Режим работы: Пн-Вс 9:00-21:00"
    )


@dp.message(F.text == "📞 Контакты")
async def contacts(message: types.Message):
    await message.answer(
        "📞 Наши контакты:\n\n"
        "Телефон: +7 (999) 123-45-67\n"
        "Email: info@aurora-beauty.ru\n"
        "Адрес: ул. Примерная, 123\n\n"
        "Или оставьте заявку — мы перезвоним!"
    )


async def main():
    print("🌸 Бот 'Аврора' запущен!")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())