"""
Family Finance AI — MVP 0.5
"""
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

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


def _safe_amount(value) -> float:
    try:
        return float(str(value).replace(",", ".").replace(" ", ""))
    except Exception:
        return 0.0


@dp.message(Command("start"))
async def cmd_start(message: Message):
    m = db.get_or_create_member(message.from_user.id, message.from_user.first_name or "Пользователь")
    name = m.name
    member_id = m.id
    await message.answer(
        f"Привет, {name}! 👋\n"
        f"Твой аккаунт создан (ID: {member_id}).\n\n"
        "Пиши траты текстом, например:\n"
        "«потратил 500 на продукты»\n"
        "или пришли фото чека 📸\n\n"
        "Команды:\n"
        "/month — расходы за месяц\n"
        "/last — последние 10 операций\n"
        "/categories — расходы по категориям"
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


@dp.message(Command("categories"))
async def cmd_categories(message: Message):
    m = db.get_or_create_member(message.from_user.id)
    rows = db.category_report(m.id)
    if not rows:
        await message.answer("Пока нет данных по категориям за этот месяц.")
        return
    lines = [f"{cat}: {total:.2f} ₽" for cat, total in rows[:20]]
    await message.answer("📊 Расходы по категориям за месяц:\n" + "\n".join(lines))


async def _handle_receipt(message: Message):
    m = db.get_or_create_member(message.from_user.id)
    await message.answer("🧾 Распознаю чек…")
    try:
        if message.photo:
            file = await bot.download(message.photo[-1])
        else:
            file = await bot.download(message.document)
        image_bytes = file.read()
    except Exception as e:
        await message.answer(f"Не удалось скачать файл: {e}")
        return

    data = ai.parse_receipt(image_bytes)
    if "error" in data or "amount" not in data:
        await message.answer(
            f"Не удалось распознать: {data.get('error', 'нет суммы')}\n"
            "Попробуй сфотографировать чек крупнее и ровнее."
        )
        return

    amount = _safe_amount(data["amount"])
    if amount <= 0:
        await message.answer("Не удалось определить сумму. Попробуй другое фото.")
        return

    tx = db.add_transaction(
        member_id=m.id,
        amount=amount,
        tx_type=data.get("type", "expense"),
        category=data.get("category", "прочее"),
        description=data.get("description", ""),
        merchant=data.get("merchant", ""),
    )
    items = data.get("items") or []
    if items:
        db.add_items(tx.id, m.id, items)

    sign = "−" if data.get("type", "expense") == "expense" else "+"
    await message.answer(
        f"✅ Записано: {sign}{amount:.2f} ₽ · {data.get('category', 'прочее')}\n"
        f"Товаров: {len(items)}"
    )


@dp.message(F.photo)
async def handle_photo(message: Message):
    await _handle_receipt(message)


@dp.message(F.document)
async def handle_document(message: Message):
    if message.document and (message.document.mime_type or "").startswith("image/"):
        await _handle_receipt(message)
    else:
        await message.answer("Пришли, пожалуйста, фото чека (как картинку).")


@dp.message(F.text & ~F.text.startswith("/"))
async def handle_text(message: Message):
    m = db.get_or_create_member(message.from_user.id)
    await message.answer("🤔 Разбираю…")
    data = ai.parse_transaction(message.text)
    if "error" in data or "amount" not in data:
        await message.answer(
            f"Не понял: {data.get('error', 'нет суммы')}\n"
            "Попробуй: «потратил 500 на продукты»"
        )
        return
    amount = _safe_amount(data["amount"])
    if amount <= 0:
        await message.answer("Не удалось определить сумму. Попробуй ещё раз.")
        return
    db.add_transaction(
        member_id=m.id,
        amount=amount,
        tx_type=data.get("type", "expense"),
        category=data.get("category", "прочее"),
        description=data.get("description", ""),
    )
    sign = "−" if data.get("type", "expense") == "expense" else "+"
    await message.answer(
        f"✅ Записано: {sign}{amount:.2f} ₽ · {data.get('category', 'прочее')}"
    )


async def main():
    db.init_db()
    db.seed_categories()
    print("Бот запущен. Ctrl+C — остановить.")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())