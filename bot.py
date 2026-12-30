"""
Family Finance AI — MVP 0.2
Три независимых аккаунта. Семейная аналитика отключена (share_scope=private).
"""
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()  # локально читает .env; на Render/Bothost просто ничего не делает

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import Message

import db
import ai

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not TOKEN:
    raise SystemExit("Не задан TELEGRAM_BOT_TOKEN")

bot = Bot(token=TOKEN)
dp = Dispatcher()


@dp.message(Command("start"))
async def cmd_start(message: Message):
    m = db.get_or_create_member(message.from_user.id, message.from_user.first_name or "Пользователь")
    await message.answer(
        f"Привет, {m.name}! 👋\n"
        f"Твой аккаунт создан (ID: {m.id}).\n\n"
        "Пиши траты текстом, например:\n"
        "«потратил 500 на продукты»\n"
        "или пришли фото чека 📸\n\n"
        "Команды:\n"
        "/month — расходы за месяц\n"
        "/last — последние 10 операций"
    )


@dp.message(Command("month"))
async def cmd_month(message: Message):
    m = db.get_or_create_member(message.from_user.id)
    exp, inc, cnt = db.month_sum(m.id)
    await message.answer(
        f"📊 За текущий месяц:\n"
        f"Расходы: {exp:.2f} ₽\n"
        f"Доходы: {inc:.2f} ₽\n"
        f"Операций: {cnt}"
    )


@dp.message(Command("last"))
async def cmd_last(message: Message):
    m = db.get_or_create_member(message.from_user.id)
    txs = db.last_transactions(m.id, 10)
    if not txs:
        await message.answer("Пока нет операций.")
        return
    lines = []
    for t in txs:
        sign = "−" if t.type == "expense" else "+"
        lines.append(f"{sign}{t.amount:.2f} ₽ · {t.category} · {t.created_at:%d.%m %H:%M}")
    await message.answer("🧾 Последние операции:\n" + "\n".join(lines))


@dp.message(F.photo)
async def handle_photo(message: Message):
    m = db.get_or_create_member(message.from_user.id)
    await message.answer("🧾 Распознаю чек…")
    photo = message.photo[-1]
    file = await bot.download(photo)
    image_bytes = file.read()
    data = ai.parse_receipt(image_bytes)
    if "error" in data:
        await message.answer(
            f"Не удалось распознать: {data['error']}\n"
            "Попробуй сфотографировать чек крупнее и ровнее."
        )
        return
    db.add_transaction(
        member_id=m.id,
        amount=float(data["amount"]),
        tx_type=data.get("type", "expense"),
        category=data.get("category", "прочее"),
        description=data.get("merchant", "") or data.get("description", ""),
    )
    sign = "−" if data.get("type", "expense") == "expense" else "+"
    await message.answer(
        f"✅ Записано: {sign}{data['amount']} ₽ · {data.get('category', 'прочее')}"
    )


@dp.message(F.text & ~F.text.startswith("/"))
async def handle_text(message: Message):
    m = db.get_or_create_member(message.from_user.id)
    await message.answer("🤔 Разбираю…")
    data = ai.parse_transaction(message.text)
    if "error" in data:
        await message.answer(f"Не понял: {data['error']}\nПопробуй: «потратил 500 на продукты»")
        return
    db.add_transaction(
        member_id=m.id,
        amount=float(data["amount"]),
        tx_type=data["type"],
        category=data.get("category", "прочее"),
        description=data.get("description", ""),
    )
    sign = "−" if data["type"] == "expense" else "+"
    await message.answer(
        f"✅ Записано: {sign}{data['amount']} ₽ · {data.get('category', 'прочее')}"
    )


async def main():
    db.init_db()
    print("Бот запущен. Ctrl+C — остановить.")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())