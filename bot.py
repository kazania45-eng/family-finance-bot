"""
Family Finance AI — MVP 1.0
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


def _pct(val: float, total: float) -> str:
    return f"{(val / total * 100):.1f}%" if total else "0.0%"


@dp.message(Command("start"))
async def cmd_start(message: Message):
    m = db.get_or_create_member(message.from_user.id, message.from_user.first_name or "Пользователь")
    name = m.name
    member_id = m.id
    await message.answer(
        f"Привет, {name}! 👋\n"
        f"Твой аккаунт создан (ID: {member_id}).\n\n"
        "Пиши траты текстом: «потратил 500 на продукты»\n"
        "Пришли фото чека 📸\n"
        "Маркетплейсы: /wb платье дочери 2500 подарок\n"
        "Или: /ozon крем 800 себе\n\n"
        "Команды:\n"
        "/month — расходы за месяц\n"
        "/last — последние 10 операций\n"
        "/categories — по категориям\n"
        "/merchants — по магазинам\n"
        "/wb_report — Wildberries по категориям\n"
        "/ozon_report — Ozon по категориям\n"
        "/total_report — всё с процентами\n"
        "/whom — по «для кого»"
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
        merch = f" · {t.merchant}" if t.merchant else ""
        whom = f" · для {t.for_whom}" if t.for_whom else ""
        gift = " 🎁" if getattr(t, "is_gift", False) else ""
        lines.append(f"{sign}{t.amount:.2f} ₽ · {t.category}{merch}{whom}{gift} · {t.created_at:%d.%m %H:%M}")
    await message.answer("🧾 Последние операции:\n" + "\n".join(lines))


@dp.message(Command("categories"))
async def cmd_categories(message: Message):
    m = db.get_or_create_member(message.from_user.id)
    rows = db.report_by_category(m.id)
    if not rows:
        await message.answer("Пока нет данных по категориям за этот месяц.")
        return
    total = sum(v for _, v in rows)
    lines = [f"Всего: {total:.2f} ₽"]
    for cat, val in rows[:20]:
        lines.append(f"{cat}: {val:.2f} ₽ ({_pct(val, total)})")
    await message.answer("📊 Расходы по категориям:\n" + "\n".join(lines))


@dp.message(Command("merchants"))
async def cmd_merchants(message: Message):
    m = db.get_or_create_member(message.from_user.id)
    rows = db.report_by_merchant(m.id)
    if not rows:
        await message.answer("Пока нет данных по магазинам.")
        return
    total = sum(v for _, v in rows)
    lines = [f"Всего: {total:.2f} ₽"]
    for merch, val in rows[:20]:
        lines.append(f"{merch}: {val:.2f} ₽ ({_pct(val, total)})")
    await message.answer("🛒 Расходы по магазинам:\n" + "\n".join(lines))


async def _marketplace_report(message: Message, merchant: str, title: str):
    m = db.get_or_create_member(message.from_user.id)
    rows = db.report_by_category(m.id, merchant=merchant)
    if not rows:
        await message.answer(f"Пока нет покупок на {merchant}.")
        return
    total = sum(v for _, v in rows)
    lines = [f"{merchant} всего: {total:.2f} ₽"]
    for cat, val in rows:
        lines.append(f"{cat}: {val:.2f} ₽ ({_pct(val, total)})")
    await message.answer(f"{title}:\n" + "\n".join(lines))


@dp.message(Command("wb_report"))
async def cmd_wb_report(message: Message):
    await _marketplace_report(message, "Wildberries", "🛒 Wildberries по категориям")


@dp.message(Command("ozon_report"))
async def cmd_ozon_report(message: Message):
    await _marketplace_report(message, "Ozon", "🛒 Ozon по категориям")


@dp.message(Command("total_report"))
async def cmd_total_report(message: Message):
    m = db.get_or_create_member(message.from_user.id)
    rows = db.report_by_category(m.id)
    if not rows:
        await message.answer("Пока нет данных.")
        return
    total = sum(v for _, v in rows)
    lines = [f"Всего: {total:.2f} ₽"]
    for cat, val in rows[:15]:
        lines.append(f"{cat}: {val:.2f} ₽ ({_pct(val, total)})")
    await message.answer("📊 Общий отчёт по категориям:\n" + "\n".join(lines))


@dp.message(Command("whom"))
async def cmd_whom(message: Message):
    m = db.get_or_create_member(message.from_user.id)
    rows = db.report_by_whom(m.id)
    if not rows:
        await message.answer("Пока нет данных по «для кого».")
        return
    total = sum(v for _, v in rows)
    lines = [f"Всего: {total:.2f} ₽"]
    for whom, val in rows:
        lines.append(f"{whom}: {val:.2f} ₽ ({_pct(val, total)})")
    await message.answer("👤 Расходы по «для кого»:\n" + "\n".join(lines))


async def _marketplace_input(message: Message, merchant: str, title: str):
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await message.answer(
            f"Напиши после команды, что купила: /{merchant.lower()} платье дочери 2500 подарок"
        )
        return
    m = db.get_or_create_member(message.from_user.id)
    data = ai.parse_marketplace_text(f"{merchant}: {parts[1].strip()}")
    if "error" in data or "amount" not in data:
        await message.answer(f"Не понял: {data.get('error', 'нет суммы')}")
        return
    amount = _safe_amount(data["amount"])
    if data.get("is_gift") and data.get("category") in (None, "", "прочее"):
        data["category"] = "Подарки"
    tx = db.add_transaction(
        member_id=m.id, amount=amount, tx_type="expense",
        category=data.get("category", "прочее"),
        description=data.get("description", ""), merchant=merchant,
        for_whom=data.get("for_whom", ""), is_gift=data.get("is_gift", False)
    )
    items = data.get("items") or []
    if items:
        db.add_items(tx.id, m.id, items)
    whom = f" · для {tx.for_whom}" if tx.for_whom else ""
    gift = " 🎁" if tx.is_gift else ""
    await message.answer(f"✅ {title}: −{amount:.2f} ₽ · {data.get('category', 'прочее')}{gift}{whom}")


@dp.message(Command("wb"))
async def cmd_wb(message: Message):
    await _marketplace_input(message, "Wildberries", "WB")


@dp.message(Command("ozon"))
async def cmd_ozon(message: Message):
    await _marketplace_input(message, "Ozon", "Ozon")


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

    qr = ai.extract_qr_from_image(image_bytes)
    data = None
    source = ""
    if qr:
        data = ai.parse_receipt_via_qr(qr)
        if data and "error" not in data:
            source = "📎 QR"

    if not data or "error" in data:
        data = ai.parse_receipt(image_bytes)
        if "error" not in data:
            source = "🤖 Vision"

    if not data or "error" in data or "amount" not in data:
        await message.answer(
            f"Не удалось распознать: {data.get('error', 'нет суммы') if data else 'пусто'}\n"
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
        for_whom=data.get("for_whom", ""),
        is_gift=data.get("is_gift", False),
    )
    items = data.get("items") or []
    if items:
        db.add_items(tx.id, m.id, items)

    cat_totals = {}
    for it in items:
        cat = it.get("category", "прочее")
        price = float(it.get("price") or 0)
        qty = float(it.get("quantity") or 1)
        cat_totals[cat] = cat_totals.get(cat, 0) + price * qty

    sign = "−" if data.get("type", "expense") == "expense" else "+"
    msg = (
        f"{source} ✅ Записано: {sign}{amount:.2f} ₽ · {data.get('category', 'прочее')}\n"
        f"Товаров: {len(items)}"
    )
    if cat_totals:
        top = sorted(cat_totals.items(), key=lambda x: -x[1])[:5]
        msg += "\nКатегории:\n" + "\n".join(f"  {cat}: {val:.2f} ₽" for cat, val in top)
    await message.answer(msg)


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

    # Принудительно определяем «для кого» по тексту
    low = message.text.lower()
    for_whom = data.get("for_whom", "")
    if not for_whom:
        if "дочер" in low or "дочк" in low:
            for_whom = "дочь"
        elif "муж" in low:
            for_whom = "муж"
        elif "себе" in low or "себя" in low or "мне" in low:
            for_whom = "я"
        elif "питом" in low or "кот" in low or "собак" in low:
            for_whom = "питомец"
        elif "семь" in low or "семей" in low:
            for_whom = "семья"
    data["for_whom"] = for_whom

    # Принудительно определяем подарок
    if "подар" in low:
        data["is_gift"] = True
        if data.get("category") in (None, "", "прочее"):
            data["category"] = "Подарки"
    db.add_transaction(
        member_id=m.id,
        amount=amount,
        tx_type=data.get("type", "expense"),
        category=data.get("category", "прочее"),
        description=data.get("description", ""),
        for_whom=data.get("for_whom", ""),
        is_gift=data.get("is_gift", False),
    )
    sign = "−" if data.get("type", "expense") == "expense" else "+"
    whom = f" · для {data['for_whom']}" if data.get("for_whom") else ""
    gift = " 🎁" if data.get("is_gift") else ""
    await message.answer(
        f"✅ Записано: {sign}{amount:.2f} ₽ · {data.get('category', 'прочее')}{whom}{gift}"
    )

@dp.message(Command("price"))
async def cmd_price(message: Message):
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Напиши: /price молоко")
        return
    m = db.get_or_create_member(message.from_user.id)
    rows = db.price_history(m.id, parts[1].strip())
    if not rows:
        await message.answer("Не нашёл покупок этого товара.")
        return
    lines = []
    for norm, name, price, qty, dt, merch in rows[:15]:
        lines.append(f"{dt:%d.%m} · {price:.2f} ₽ · {merch or 'магазин'} · {name}")
    await message.answer("💲 История цен:\n" + "\n".join(lines))


@dp.message(Command("compare"))
async def cmd_compare(message: Message):
    m = db.get_or_create_member(message.from_user.id)
    cur, prev = db.compare_months(m.id)
    cats = set(cur) | set(prev)
    if not cats:
        await message.answer("Пока нет данных для сравнения.")
        return
    lines = []
    for cat in sorted(cats):
        c = cur.get(cat, 0)
        p = prev.get(cat, 0)
        if p == 0:
            diff = "новое"
        else:
            pct = (c - p) / p * 100
            diff = f"{pct:+.0f}%"
        lines.append(f"{cat}: {c:.2f} ₽ (было {p:.2f}, {diff})")
    await message.answer("📈 Сравнение с прошлым месяцем:\n" + "\n".join(lines[:20]))


@dp.message(Command("basket"))
async def cmd_basket(message: Message):
    m = db.get_or_create_member(message.from_user.id)
    rows = db.basket(m.id, 20)
    if not rows:
        await message.answer("Пока нет данных по корзине.")
        return
    lines = [f"{name}: {cnt} раз, всего {total:.2f} ₽, последняя {last:.2f} ₽"
             for name, cnt, total, last in rows]
    await message.answer("🧺 Продуктовая корзина:\n" + "\n".join(lines))


@dp.message(Command("family"))
async def cmd_family(message: Message):
    rows = db.family_summary()
    lines = [f"{name}: {exp:.2f} ₽" for name, exp in rows]
    await message.answer("👨‍👩‍👧 Семья за месяц:\n" + "\n".join(lines))


@dp.message(Command("fix"))
async def cmd_fix(message: Message):
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Напиши: /fix Одежда и обувь")
        return
    m = db.get_or_create_member(message.from_user.id)
    tx_id = db.last_transaction_id(m.id)
    if not tx_id:
        await message.answer("Нет операций для исправления.")
        return
    if db.update_transaction(tx_id, m.id, category=parts[1].strip()):
        await message.answer(f"✅ Категория последней операции изменена на «{parts[1].strip()}»")
    else:
        await message.answer("Не удалось изменить.")


@dp.message(Command("fixwhom"))
async def cmd_fixwhom(message: Message):
    parts = message.text.split(maxsplit=1)
    if len(parts) < 2:
        await message.answer("Напиши: /fixwhom дочь")
        return
    m = db.get_or_create_member(message.from_user.id)
    tx_id = db.last_transaction_id(m.id)
    if not tx_id:
        await message.answer("Нет операций для исправления.")
        return
    if db.update_transaction(tx_id, m.id, for_whom=parts[1].strip().lower()):
        await message.answer(f"✅ «Для кого» последней операции: {parts[1].strip()}")
    else:
        await message.answer("Не удалось изменить.")

# ── Семья ──────────────────────────────────────────────────────────────

@dp.message(Command("whoami"))
async def cmd_whoami(message: Message):
    m = db.get_or_create_member(message.from_user.id, message.from_user.first_name or "Пользователь")
    await message.answer(
        f"👤 {m.name}\nID: {m.id}\nTelegram ID: {m.telegram_id}\nРоль: {m.role}"
    )


@dp.message(Command("family"))
async def cmd_family(message: Message):
    rows = db.family_summary()
    lines = [f"{name} (id {mid}, {role}): {exp:.2f} ₽" for name, mid, role, exp in rows]
    await message.answer("👨‍👩‍👧 Семья за месяц:\n" + "\n".join(lines))


@dp.message(Command("invite"))
async def cmd_invite(message: Message):
    parts = message.text.split(maxsplit=2)
    if len(parts) < 3:
        await message.answer("Напиши: /invite <telegram_id> <имя>")
        return
    try:
        tg_id = int(parts[1])
    except ValueError:
        await message.answer("Telegram ID должен быть числом.")
        return
    name = parts[2].strip()
    m = db.get_or_create_member(tg_id, name)
    await message.answer(f"✅ Участник {m.name} добавлен (id {m.id}). Пусть напишет /start боту.")


# ── Бюджеты ────────────────────────────────────────────────────────────

@dp.message(Command("budget"))
async def cmd_budget(message: Message):
    m = db.get_or_create_member(message.from_user.id)
    parts = message.text.split(maxsplit=3)
    if len(parts) >= 2 and parts[1].lower() == "set":
        if len(parts) < 4:
            await message.answer("Напиши: /budget set <категория> <сумма>")
            return
        category = parts[2].strip()
        try:
            limit = float(parts[3].replace(",", "."))
        except ValueError:
            await message.answer("Сумма должна быть числом.")
            return
        db.set_budget(m.id, category, limit)
        await message.answer(f"✅ Лимит на «{category}»: {limit:.2f} ₽")
        return
    rows = db.list_budgets(m.id)
    if not rows:
        await message.answer("Бюджеты не заданы. Напиши: /budget set <категория> <сумма>")
        return
    lines = []
    for bid, cat, lim, spent in rows:
        pct = spent / lim * 100 if lim else 0
        lines.append(f"{cat}: {spent:.2f} / {lim:.2f} ₽ ({pct:.0f}%)")
    await message.answer("📊 Бюджеты:\n" + "\n".join(lines))


# ── Регулярные платежи ─────────────────────────────────────────────────

@dp.message(Command("recurring"))
async def cmd_recurring(message: Message):
    m = db.get_or_create_member(message.from_user.id)
    parts = message.text.split(maxsplit=5)
    if len(parts) >= 2 and parts[1].lower() == "add":
        if len(parts) < 5:
            await message.answer("Напиши: /recurring add <сумма> <категория> <описание> [день]")
            return
        try:
            amount = float(parts[2].replace(",", "."))
        except ValueError:
            await message.answer("Сумма должна быть числом.")
            return
        category = parts[3].strip()
        description = parts[4].strip()
        day = 1
        if len(parts) >= 6:
            try:
                day = int(parts[5])
            except ValueError:
                day = 1
        db.add_recurring(m.id, amount, category, description, day)
        await message.answer(f"✅ Регулярный платёж: {amount:.2f} ₽ · {category} · {description} · {day} число")
        return
    if len(parts) >= 2 and parts[1].lower() == "del":
        if len(parts) < 3:
            await message.answer("Напиши: /recurring del <id>")
            return
        try:
            rid = int(parts[2])
        except ValueError:
            await message.answer("ID должен быть числом.")
            return
        if db.delete_recurring(m.id, rid):
            await message.answer(f"✅ Удалён платёж #{rid}")
        else:
            await message.answer("Не найден.")
        return
    rows = db.list_recurring(m.id)
    if not rows:
        await message.answer("Регулярных платежей нет. Напиши: /recurring add <сумма> <категория> <описание> [день]")
        return
    lines = [f"#{r.id}: {r.amount:.2f} ₽ · {r.category} · {r.description} · {r.day_of_month} число"
             for r in rows]
    await message.answer("🔁 Регулярные платежи:\n" + "\n".join(lines))


# ── Напоминания (проверка раз в час) ───────────────────────────────────

async def _reminder_loop():
    while True:
        try:
            members = db.family_summary()
            for name, mid, role, _ in members:
                due = db.due_recurring(mid)
                for r in due:
                    member = db.find_member_by_tg_by_id(mid)
                    if member:
                        try:
                            await bot.send_message(
                                member.telegram_id,
                                f"🔔 Напоминание: {r.description}\n"
                                f"Сумма: {r.amount:.2f} ₽ · {r.category}\n"
                                f"День: {r.day_of_month}"
                            )
                        except Exception:
                            pass
                    db.mark_recurring_reminded(r.id)
        except Exception:
            pass
        await asyncio.sleep(3600)


async def main():
    db.init_db()
    db.seed_categories()
    asyncio.create_task(_reminder_loop())
    print("Бот запущен. Ctrl+C — остановить.")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())